"""Build copyright-free maps for off-screen flashlight caster and door checks.

Load the generated PK3 after Local-Flashlight.pk3 with any Doom II compatible
IWAD. No original game artwork or maps are copied into this fixture.
"""

import argparse
import io
from pathlib import Path
import struct
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from PIL import Image, ImageDraw
from PIL.PngImagePlugin import PngInfo

from gallery import Map, png, wad


BLOCKER = 30191
FILL = 30192


def room(closed, steep=False):
    level = Map()
    xs = (-128, -24, -16, 128)
    ys = (-80, -52, -44, -40, -24, 224)
    sectors = {}
    for row in range(len(ys) - 1):
        for col in range(len(xs) - 1):
            index = level.sector(ft="FCLFLOOR", light=40)
            level.rows["sector"][index].update(heightceiling=160, textureceiling="FCLCEIL")
            if row == 1 and col == 1:
                level.rows["sector"][index].update(id=101, heightceiling=0 if closed else 160)
            sectors[col, row] = index

    # Every grid cell is a distinct sector. The narrow caster cell is wholly
    # outside a 30-degree camera frustum, but the offset lamp sees through it.
    for row in range(len(ys) - 1):
        for col in range(len(xs)):
            if col == 0:
                front, back = sectors[0, row], None
                a, b = (xs[col], ys[row]), (xs[col], ys[row + 1])
            elif col == len(xs) - 1:
                front, back = sectors[col - 1, row], None
                a, b = (xs[col], ys[row + 1]), (xs[col], ys[row])
            else:
                front, back = sectors[col, row], sectors[col - 1, row]
                a, b = (xs[col], ys[row]), (xs[col], ys[row + 1])
            level.line(a, b, front, back, texture="FCLWALL")

    for row in range(len(ys)):
        for col in range(len(xs) - 1):
            if row == 0:
                front, back = sectors[col, 0], None
                a, b = (xs[col + 1], ys[row]), (xs[col], ys[row])
            elif row == len(ys) - 1:
                front, back = sectors[col, row - 1], None
                a, b = (xs[col], ys[row]), (xs[col + 1], ys[row])
            else:
                front, back = sectors[col, row - 1], sectors[col, row]
                a, b = (xs[col], ys[row]), (xs[col + 1], ys[row])
            level.line(a, b, front, back, texture="FCLWALL")
    level.thing(1, 0, -64, angle=90)
    if steep:
        # The same upright source card can intercept the steep beam and cast
        # onto the ceiling; no new sprite or shadow implementation is needed.
        level.thing(BLOCKER, -16, -44, z=64, angle=270, id=101)
    else:
        level.thing(BLOCKER, -20, -32, angle=270, id=101)
    level.thing(FILL, 96, 160, z=64)
    return level


ZSCRIPT = '''version "4.10"
class SDVKContinuityBlocker : Actor
{
    Default
    {
        Radius 4;
        Height 64;
        Health 1000000;
        +SOLID
        +SHOOTABLE
        +NOGRAVITY
        +NOBLOOD
    }
    States { Spawn: FCLB A -1; Stop; }
}
class SDVKContinuityFill : PointLightAttenuated
{
    Default
    {
        Args 0, 0, 160, 128;
        +DYNAMICLIGHT.NOSHADOWMAP
    }
    States { Spawn: TNT1 A -1; Stop; }
}
class SDVKContinuityHandler : EventHandler
{
    SDVKContinuityBlocker LifeActor;
    int LifeGeneration;

    void LifecycleTick()
    {
        int phase = (level.time / 8) % 4;
        if (LifeGeneration == 0)
        {
            let actors = level.CreateActorIterator(101, "SDVKContinuityBlocker");
            LifeActor = SDVKContinuityBlocker(actors.Next());
            LifeGeneration = 1;
            if (LifeActor != null) LifeActor.ChangeTid(1000 + LifeGeneration);
        }
        if (phase == 0 || phase == 3)
        {
            if (LifeActor == null)
            {
                LifeGeneration++;
                LifeActor = SDVKContinuityBlocker(Actor.Spawn("SDVKContinuityBlocker", (-20,-32,0), NO_REPLACE));
                if (LifeActor != null) LifeActor.ChangeTid(1000 + LifeGeneration);
            }
            if (LifeActor != null)
            {
                LifeActor.Health = 1000000;
                LifeActor.bSolid = true;
                LifeActor.bShootable = true;
            }
        }
        else if (phase == 1 && LifeActor != null)
        {
            LifeActor.Health = 0;
            LifeActor.bSolid = false;
            LifeActor.bShootable = false;
        }
        else if (phase == 2 && LifeActor != null)
        {
            LifeActor.Destroy();
            LifeActor = null;
        }
        // WorldTick runs before Level->time++ in P_Ticker. Tag the completed
        // tic explicitly so the verifier joins real state to rendered frames.
        Console.Printf("FLC_LIFE render_tic=%d phase=%d generation=%d tid=%d exists=%d solid=%d health=%d",
            level.time + 1, phase, LifeGeneration, LifeActor != null ? LifeActor.tid : 0,
            LifeActor != null, LifeActor != null && LifeActor.bSolid, LifeActor != null ? LifeActor.Health : 0);
    }

    override void WorldTick()
    {
        if (level.MapName != "FLCSTILL" && level.MapName != "FLCDOOR" && level.MapName != "FLCMOVE" && level.MapName != "FLCLIFE" && level.MapName != "FLCSTEEP") return;
        if (level.time == 1)
        {
            let lamp = SDVKLocalFlashlightHandler(EventHandler.Find("SDVKLocalFlashlightHandler"));
            let setting = CVar.FindCVar('flc_beam');
            if (lamp != null) lamp.Enabled[0] = setting != null && setting.GetBool();
        }
        if (level.MapName == "FLCLIFE")
        {
            LifecycleTick();
            return;
        }
        if (level.MapName == "FLCSTEEP")
        {
            let pawn = players[0].mo;
            if (pawn == null) return;
            players[0].MinPitch = -89;
            players[0].MaxPitch = 89;
            pawn.Vel = (0, 0, 0);
            pawn.A_SetAngle(90, SPF_INTERPOLATE);
            pawn.A_SetPitch(-(78.5 + 7*sin((level.time % 32)*11.25)), SPF_INTERPOLATE);
            Console.Printf("FLC_STEEP render_tic=%d phase=%d pitch=%.8f",
                level.time + 1, level.time % 32, pawn.Pitch);
            return;
        }
        if (level.MapName != "FLCMOVE")
        {
            if (level.time == 3) level.SetFrozen(true);
            return;
        }
        let pawn = players[0].mo;
        if (pawn == null) return;
        pawn.Vel = (0.12*cos(level.time*6), 0.12*sin(level.time*6), 0);
        pawn.A_SetAngle(90 + 6*sin(level.time*3), SPF_INTERPOLATE);
        pawn.A_SetPitch(5*sin(level.time*5), SPF_INTERPOLATE);
        let actors = level.CreateActorIterator(101, "SDVKContinuityBlocker");
        let blocker = Actor(actors.Next());
        if (blocker != null)
        {
            blocker.Vel = (0.10*cos(level.time*7), 0.10*sin(level.time*7), 0);
            Console.Printf("FLC_MOTION tic=%d actor=(%.5f,%.5f,%.5f) pawn=(%.5f,%.5f,%.5f)",
                level.time, blocker.Pos.X, blocker.Pos.Y, blocker.Pos.Z, pawn.Pos.X, pawn.Pos.Y, pawn.Pos.Z);
        }
    }
}
'''


def blocker():
    image = Image.new("RGBA", (8, 64))
    draw = ImageDraw.Draw(image)
    draw.rectangle((1, 0, 6, 63), fill=(205, 205, 205, 255))
    # Put the opening near the lamp's eye height so its projected light reaches
    # the visible rear wall instead of falling below the fixture's floor.
    draw.rectangle((3, 8, 4, 20), fill=(0, 0, 0, 0))
    metadata = PngInfo()
    metadata.add(b"grAb", struct.pack(">ii", 4, 64))
    buffer = io.BytesIO()
    image.save(buffer, "PNG", pnginfo=metadata)
    return buffer.getvalue()


def build(path):
    members = {
        "maps/FLCSTILL.wad": wad("FLCSTILL", room(False).text()),
        "maps/FLCDOOR.wad": wad("FLCDOOR", room(True).text()),
        "maps/FLCMOVE.wad": wad("FLCMOVE", room(False).text()),
        "maps/FLCLIFE.wad": wad("FLCLIFE", room(False).text()),
        "maps/FLCSTEEP.wad": wad("FLCSTEEP", room(False, steep=True).text()),
        "sprites/FCLBA0.png": blocker(),
        "textures/FCLWALL.png": png(Image.new("RGB", (64, 64), (100, 100, 100))),
        "textures/FCLFLOOR.png": png(Image.new("RGB", (64, 64), (88, 88, 88))),
        "textures/FCLCEIL.png": png(Image.new("RGB", (64, 64), (80, 80, 80))),
        "ZSCRIPT": ZSCRIPT,
        "CVARINFO": "server bool flc_beam = true;\n",
        "MAPINFO": f'''GameInfo {{ AddEventHandlers = "SDVKContinuityHandler" }}
DoomEdNums {{ {BLOCKER} = SDVKContinuityBlocker {FILL} = SDVKContinuityFill }}
map FLCSTILL "Off-screen caster continuity" {{ next = "FLCDOOR" nointermission }}
map FLCDOOR "Closed door negative" {{ next = "FLCSTILL" nointermission }}
map FLCMOVE "Uncapped moving flashlight" {{ next = "FLCSTILL" nointermission }}
map FLCLIFE "Caster lifetime continuity" {{ next = "FLCSTILL" nointermission }}
map FLCSTEEP "Steep flashlight projection continuity" {{ next = "FLCSTILL" nointermission }}
''',
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(path, "w") as archive:
        for name, data in members.items():
            archive.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    build(parser.parse_args().out)
