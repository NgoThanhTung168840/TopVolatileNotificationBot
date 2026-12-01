from pathlib import Path

ROOT = Path(__file__).parents[2]


def test_dockerfile_runs_as_non_root_without_copying_environment() -> None:
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")

    assert "FROM python:3.12.8-slim-bookworm" in dockerfile
    assert "USER 10001:10001" in dockerfile
    assert 'ENTRYPOINT ["python", "-m", "app.main"]' in dockerfile
    assert "--requirement requirements.lock" in dockerfile
    assert "COPY . " not in dockerfile
    assert ".env" not in dockerfile


def test_compose_is_read_only_restartable_and_has_no_data_volume() -> None:
    compose = (ROOT / "compose.yaml").read_text(encoding="utf-8")

    assert "restart: unless-stopped" in compose
    assert "read_only: true" in compose
    assert "tmpfs:" in compose
    assert "no-new-privileges:true" in compose
    assert "cap_drop:" in compose
    assert "volumes:" not in compose
    assert "ports:" not in compose


def test_docker_context_excludes_real_environment_and_runtime_artifacts() -> None:
    ignored = (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()

    assert ".env" in ignored
    assert ".env.*" in ignored
    assert "!.env.example" in ignored
    assert ".git" in ignored
    assert ".venv" in ignored
