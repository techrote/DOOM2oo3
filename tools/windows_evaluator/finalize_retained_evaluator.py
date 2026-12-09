"""Record the retained artifact returned by the upload action."""
from pathlib import Path
import json
import os
import subprocess
out = Path("delivery")
receipt = json.loads((out / "EVALUATOR-VERIFICATION.json").read_text())
artifact_id = int(os.environ["RETAINED_ARTIFACT_ID"])
artifact = json.loads(subprocess.check_output(
    ["gh", "api", f"repos/{os.environ['GH_REPO']}/actions/artifacts/{artifact_id}"],
    text=True, timeout=45))
assert not artifact["expired"]
digest = os.environ["RETAINED_ARTIFACT_DIGEST"]
if not digest.startswith("sha256:"):
    digest = "sha256:" + digest
assert artifact["digest"] == digest
assert artifact["workflow_run"]["id"] == int(os.environ["GITHUB_RUN_ID"])
receipt["status"] = "QUALIFIED_PACKAGE_RETAINED"
receipt["retained_artifact"] = {
    "id": artifact_id, "url": os.environ["RETAINED_ARTIFACT_URL"],
    "name": artifact["name"], "bytes": artifact["size_in_bytes"],
    "digest": digest, "expires_at": artifact["expires_at"],
    "delivery_run": int(os.environ["GITHUB_RUN_ID"])}
(out / "EVALUATOR-DELIVERY.json").write_text(json.dumps(receipt, indent=2) + "\n")
with (out / "EVALUATOR-README.md").open("a", encoding="utf-8") as stream:
    stream.write(f"\n[Download the verified evaluator artifact]({receipt['retained_artifact']['url']}).\n")
    stream.write(f"Artifact expires: {artifact['expires_at']}. The inner ZIP checksum above is separate from the outer artifact digest.\n")
print(json.dumps(receipt, indent=2))
