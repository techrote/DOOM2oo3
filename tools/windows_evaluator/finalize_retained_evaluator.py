"""Finalize retention metadata without confusing uploaded and published bytes."""
from pathlib import Path
import hashlib
import json
import os
import re
import subprocess


def describe(path):
    with path.open("rb") as stream:
        sha256 = hashlib.file_digest(stream, "sha256").hexdigest()
    return {"bytes": path.stat().st_size, "sha256": sha256}


out = Path("delivery")
verification_path = out / "EVALUATOR-VERIFICATION.json"
receipt = json.loads(verification_path.read_text())
assert receipt["status"] == "QUALIFIED_PACKAGE_VERIFIED_FOR_RETENTION"
assert receipt["physical_gpu_acceptance"] == "PENDING"
source = receipt["source"]["commit"]
harness = {"commit": os.environ["GITHUB_SHA"], "run_id": int(os.environ["GITHUB_RUN_ID"])}
assert receipt["delivery_harness"] == harness
assert re.fullmatch(r"[0-9a-f]{40}", source)
# Preserve the exact pre-upload bytes, including the verification receipt added
# after its own payload hash map was written. The final delivery receipt cannot
# be inside an artifact which has already been uploaded.
uploaded_files = receipt.pop("files")
for name, expected in uploaded_files.items():
    assert describe(out / name) == expected, "Payload changed after verification: " + name
uploaded_files[verification_path.name] = describe(verification_path)
assert {path.name for path in out.iterdir() if path.is_file()} == set(uploaded_files)
artifact_id = int(os.environ["RETAINED_ARTIFACT_ID"])
artifact = json.loads(subprocess.check_output(
    ["gh", "api", f"repos/{os.environ['GH_REPO']}/actions/artifacts/{artifact_id}"],
    text=True, timeout=45))
assert artifact["id"] == artifact_id and not artifact["expired"]
assert artifact["name"] == "Doom2OO3-Windows-evaluator-" + source
digest = os.environ["RETAINED_ARTIFACT_DIGEST"]
if not digest.startswith("sha256:"):
    digest = "sha256:" + digest
assert re.fullmatch(r"sha256:[0-9a-f]{64}", digest)
assert artifact["digest"] == digest
assert artifact["workflow_run"]["id"] == harness["run_id"]
assert artifact["workflow_run"]["head_sha"] == harness["commit"]
assert artifact["size_in_bytes"] > 0
receipt["schema"] = "doom2oo3/retained-evaluator-delivery/v1"
receipt["status"] = "QUALIFIED_PACKAGE_RETAINED"
receipt["retained_artifact"] = {
    "id": artifact_id, "url": os.environ["RETAINED_ARTIFACT_URL"],
    "name": artifact["name"], "bytes": artifact["size_in_bytes"],
    "digest": digest, "expires_at": artifact["expires_at"],
    "delivery_run": harness["run_id"], "files": uploaded_files,
    "includes_delivery_receipt": False}
with (out / "EVALUATOR-README.md").open("a", encoding="utf-8") as stream:
    stream.write(f"\n[Download the verified evaluator artifact]({receipt['retained_artifact']['url']}).\n")
    stream.write(f"Artifact expires: {artifact['expires_at']}. The inner ZIP checksum above is separate from the outer artifact digest.\n")
    stream.write("\nEVALUATOR-DELIVERY.json is a separate receipt published after the evaluator upload. It is available in this evidence branch and the delivery-receipt artifact; it is not inside the evaluator artifact. This published README adds the download link to the uploaded README, and the receipt records both byte identities separately.\n")
receipt["published_readme"] = {
    "evidence_path": "README.md", "receipt_artifact_path": "EVALUATOR-README.md",
    **describe(out / "EVALUATOR-README.md")}
receipt["delivery_receipt_scope"] = {
    "file": "EVALUATOR-DELIVERY.json",
    "locations": ["evidence branch", "evaluator-delivery-receipt artifact"],
    "inside_retained_evaluator_artifact": False}
(out / "EVALUATOR-DELIVERY.json").write_text(json.dumps(receipt, indent=2) + "\n")
print(json.dumps(receipt, indent=2))
