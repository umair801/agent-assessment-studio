import pytest
from fastapi.testclient import TestClient

from assess.app import create_app

client = TestClient(create_app())


def test_health():
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok" and r.json()["tasks"] == 3


def test_index_served():
    r = client.get("/")
    assert r.status_code == 200 and "Agent Assessment Studio" in r.text


def test_task_list_and_detail():
    tasks = client.get("/api/tasks").json()
    assert {t["id"] for t in tasks} == {"refund_desk", "invoice_recon", "appointment_resched"}
    d = client.get("/api/tasks/invoice_recon").json()
    assert "R1." in d["instructions"] and d["lint"]["clean"] and "starter" in d["agents"]
    assert any(a["kind"] == "broken" for a in d["agents"].values())


def test_unknown_task_is_404():
    assert client.get("/api/tasks/nope").status_code == 404


@pytest.mark.parametrize("task", ["refund_desk", "invoice_recon", "appointment_resched"])
def test_run_reference_and_starter(task):
    d = client.get(f"/api/tasks/{task}").json()
    ref = next(k for k, a in d["agents"].items() if a["kind"] == "reference")
    ok = client.post(f"/api/tasks/{task}/run", json={"agent": ref}).json()
    assert ok["verdict"] == "pass" and ok["scenarios_passed"] == ok["scenarios_total"]
    bad = client.post(f"/api/tasks/{task}/run", json={"agent": "starter"}).json()
    assert bad["verdict"] == "fail" and bad["scenarios_passed"] == 0


def test_only_shipped_agents_run():
    for name in ("../../etc/passwd", "os.system", "print('x')", "invoice_recon"):
        r = client.post("/api/tasks/refund_desk/run", json={"agent": name})
        assert r.status_code == 400
    # a mutant from another task is not selectable here either
    other = next(iter(client.get("/api/tasks/invoice_recon").json()["agents"]))
    assert other  # sanity
    assert client.post("/api/tasks/refund_desk/run", json={"agent": "first_page_only"}).status_code == 400


def test_no_upload_endpoint():
    assert client.post("/api/upload", json={"code": "x"}).status_code in (404, 405)
    assert client.get("/docs").status_code == 404 and client.get("/openapi.json").status_code == 404


def test_mutation_endpoint():
    r = client.get("/api/tasks/appointment_resched/mutation").json()
    assert r["mutants_caught"] == r["mutants_total"] == 9


def test_report_endpoint_validates():
    r = client.post("/api/report", json={"task": "refund_desk", "minutes": 95, "unclear": ["what is the window?"], "hardest_req": "R4", "perceived": "harder", "agent": "starter"})
    body = r.json()
    assert r.status_code == 200 and body["revise_task_text"] is True and body["result"]["verdict"] == "fail"
    assert client.post("/api/report", json={"task": "refund_desk", "minutes": -5}).status_code == 422
    assert client.post("/api/report", json={"task": "refund_desk", "unclear": ["x"] * 11}).status_code == 422
