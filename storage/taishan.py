import os
from typing import Optional

import taishan  # type: ignore

deploy_env = os.getenv("DEPLOY_ENV", "uat")


def get_taishan_token() -> str:
    if deploy_env == "uat":
        return "ai_agent"
    return "16b21e07d5a11b21"


class TaishanClient:
    _table: str
    _client: taishan.TaishanClient

    def __init__(self, table: str, token: str):
        self._table = table
        self._client = taishan.TaishanClient(deploy_env=deploy_env)
        self._client.add_table(table=table, token=token)

    def put(self, key: str, value: str):
        key_bytes = key.encode("utf-8")
        value_bytes = value.encode("utf-8")
        response = self._client.put(self._table, key_bytes, value_bytes)
        if not response:
            raise Exception("[taishan] put failed, no response")
        if response.status.err_no != 0:
            raise Exception(f"[taishan] put failed err: {response.status.msg}")

    def get(self, key: str) -> Optional[str]:
        key_bytes = key.encode("utf-8")
        response = self._client.get(self._table, key_bytes)
        if not response:
            raise Exception("[taishan] get failed, no response")
        if response.record.status.err_no == 0:
            return str(response.record.columns[0].value.decode("utf-8"))
        if response.record.status.err_no == 404:
            return None
        raise Exception(f"[taishan] get failed err: {response.record.status.msg}")


taishan_client = TaishanClient(
    table="ai_agent",
    token=get_taishan_token(),
)


def get_taishan_client() -> TaishanClient:
    return taishan_client
