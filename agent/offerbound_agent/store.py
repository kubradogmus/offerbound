"""Where the agent keeps its memory: a private S3 bucket (config, CVs, screenshots, reports)
and a DynamoDB table (every job it has looked at and every application it has made).

A LocalStore with the same methods runs everything from a folder, for tests and dry runs.
"""
from __future__ import annotations

import datetime as dt
import json
import time
from pathlib import Path


class LocalStore:
    def __init__(self, root: str):
        self.root = Path(root)
        (self.root / "state").mkdir(parents=True, exist_ok=True)
        self._state = self.root / "state" / "seen.json"
        self.seen = json.loads(self._state.read_text()) if self._state.exists() else {}

    def read_text(self, key: str) -> str | None:
        p = self.root / key
        return p.read_text(encoding="utf-8") if p.exists() else None

    def local_file(self, key: str, tmp: Path) -> str:
        return str(self.root / key)

    def put_file(self, key: str, path: str):
        dst = self.root / key
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(Path(path).read_bytes())

    def put_text(self, key: str, text: str):
        dst = self.root / key
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(text, encoding="utf-8")

    def get_job(self, key: str) -> dict | None:
        return self.seen.get(key)

    def put_job(self, key: str, item: dict):
        self.seen[key] = item
        self._state.write_text(json.dumps(self.seen, indent=1))

    def applied(self) -> list[dict]:
        return [v for v in self.seen.values() if v.get("status") in ("submitted", "unconfirmed")]


class AwsStore:
    def __init__(self, bucket: str, table: str, region: str = "eu-west-1"):
        import boto3
        self.s3 = boto3.client("s3", region_name=region)
        self.table = boto3.resource("dynamodb", region_name=region).Table(table)
        self.bucket = bucket

    def read_text(self, key: str) -> str | None:
        try:
            return self.s3.get_object(Bucket=self.bucket, Key=key)["Body"].read().decode("utf-8")
        except self.s3.exceptions.NoSuchKey:
            return None

    def local_file(self, key: str, tmp: Path) -> str:
        dst = tmp / key.replace("/", "_")
        if not dst.exists():
            self.s3.download_file(self.bucket, key, str(dst))
        return str(dst)

    def put_file(self, key: str, path: str):
        self.s3.upload_file(path, self.bucket, key, ExtraArgs={"ServerSideEncryption": "AES256"})

    def put_text(self, key: str, text: str):
        self.s3.put_object(Bucket=self.bucket, Key=key, Body=text.encode("utf-8"),
                           ServerSideEncryption="AES256", ContentType="text/plain; charset=utf-8")

    def get_job(self, key: str) -> dict | None:
        return self.table.get_item(Key={"pk": key}).get("Item")

    def put_job(self, key: str, item: dict):
        item = {**item, "pk": key}
        # Jobs we only looked at expire after 45 days so a reposted role gets a fresh look;
        # applications never expire.
        if item.get("status") not in ("submitted", "unconfirmed"):
            item["expires"] = int(time.time()) + 45 * 86400
        self.table.put_item(Item=item)

    def applied(self) -> list[dict]:
        from boto3.dynamodb.conditions import Attr
        items, kw = [], {"FilterExpression": Attr("status").is_in(["submitted", "unconfirmed"])}
        while True:
            r = self.table.scan(**kw)
            items += r["Items"]
            if "LastEvaluatedKey" not in r:
                return items
            kw["ExclusiveStartKey"] = r["LastEvaluatedKey"]


def today() -> str:
    return dt.date.today().isoformat()
