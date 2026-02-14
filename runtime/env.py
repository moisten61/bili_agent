import os

deploy_env: str = os.environ.get("DEPLOY_ENV", "").lower()
debug_env: str = os.environ.get("DEBUG", "").lower()


def is_prod() -> bool:
    if deploy_env == "":
        return False
    return deploy_env == "prod"


def is_uat() -> bool:
    if deploy_env == "":
        return False
    return deploy_env == "uat"


def is_pre() -> bool:
    if deploy_env == "":
        return False
    return deploy_env == "pre"
