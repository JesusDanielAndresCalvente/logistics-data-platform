import argparse
import json
import os
import re
from hashlib import sha256
from pathlib import Path

from azure.core.exceptions import ResourceExistsError
from azure.storage.blob import BlobServiceClient


CONTAINER = "logistics-parquet"
DATASETS = ("orders", "shipments", "delivery_performance")


def snapshot_files(root, snapshot_id):
    if not re.fullmatch(r"snapshot-[0-9a-f]{32}", snapshot_id):
        raise ValueError("Expected the snapshot identifier printed by the Spark export")
    snapshot = root / snapshot_id
    files = []
    for dataset in DATASETS:
        directory = snapshot / dataset
        parts = sorted(directory.glob("part-*.parquet"))
        if not (directory / "_SUCCESS").is_file() or not parts:
            raise ValueError(f"{dataset} is missing or incomplete in {snapshot_id}")
        files.extend(parts)
    return snapshot, files


def upload_once(blob, contents):
    try:
        blob.upload_blob(contents, overwrite=False)
    except ResourceExistsError:
        # A retry can reuse a blob only if it matches the local file byte for byte.
        if blob.download_blob().readall() != contents:
            raise ValueError(f"Existing blob has different contents: {blob.blob_name}") from None
        return False
    return True


def publish(container, root, snapshot_id):
    snapshot, files = snapshot_files(root, snapshot_id)
    try:
        container.create_container()
    except ResourceExistsError:
        pass

    entries = []
    uploaded = 0
    for path in files:
        name = f"{snapshot_id}/{path.relative_to(snapshot).as_posix()}"
        contents = path.read_bytes()
        uploaded += upload_once(container.get_blob_client(name), contents)
        entries.append({"blob": name, "bytes": len(contents), "sha256": sha256(contents).hexdigest()})

    # Publish the manifest last so consumers can identify a complete upload.
    manifest = json.dumps({"snapshot": snapshot_id, "files": entries}, indent=2).encode("utf-8")
    upload_once(container.get_blob_client(f"{snapshot_id}/manifest.json"), manifest)
    return uploaded, len(files)


def main():
    parser = argparse.ArgumentParser(description="Publish a completed Parquet snapshot to Blob Storage")
    parser.add_argument("snapshot_id", help="Snapshot directory name printed by the Spark export")
    args = parser.parse_args()
    with BlobServiceClient.from_connection_string(
        os.environ["AZURE_STORAGE_CONNECTION_STRING"], api_version="2023-11-03"
    ) as service:
        uploaded, total = publish(service.get_container_client(CONTAINER), Path("data/parquet"), args.snapshot_id)
    print(f"{CONTAINER}/{args.snapshot_id}: {uploaded} new Parquet files, {total - uploaded} already present")


if __name__ == "__main__":
    main()
