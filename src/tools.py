"""FEATURE: Tools (@tool decorator).

Tools are how the model acts on the world. In production this is the seam where
the LLM meets real APIs; here every tool returns realistic mock data so the demo
runs with zero cloud credentials.
"""

from langchain.tools import tool

# Mock inventory. The private_ip values exist so the OutputGuardrail has
# something realistic to redact when the model repeats tool output.
_VMS = {
    "vm-web-01": {"status": "running", "uptime": "42 days", "region": "qatar-central", "private_ip": "10.20.1.15"},
    "vm-web-02": {"status": "running", "uptime": "17 days", "region": "qatar-central", "private_ip": "10.20.1.16"},
    "vm-db-01": {"status": "running", "uptime": "98 days", "region": "westeurope", "private_ip": "10.20.2.10"},
    "vm-batch-01": {"status": "stopped", "uptime": "0 days", "region": "westeurope", "private_ip": "10.20.3.7"},
    "vm-cache-01": {"status": "running", "uptime": "5 days", "region": "uaenorth", "private_ip": "10.20.4.4"},
}

_DISKS = {
    "vm-web-01": {"/": "61%", "/var/log": "83%"},
    "vm-web-02": {"/": "44%", "/var/log": "39%"},
    "vm-db-01": {"/": "72%", "/data": "88%"},
    "vm-batch-01": {"/": "12%"},
    "vm-cache-01": {"/": "35%"},
}

_RUNBOOK = {
    "patching": "Patching: apply OS patches in a canary ring first (vm-web-02), soak 24h, then roll fleet-wide during the Sunday window.",
    "backup": "Backups: databases snapshot every 6h to the paired region; verify restore quarterly with a fire-drill restore to a scratch VM.",
    "incident": "Incident response: page the on-call, open a bridge, capture a timeline. Never restart a database VM without a snapshot taken in the last hour.",
    "disk": "Disk pressure: above 80% usage, rotate logs first (logrotate -f), then extend the disk. Never delete files manually on database VMs.",
    "restart": "Service restarts: drain the node from the load balancer, restart, verify health endpoint returns 200, then re-enroll.",
}


# The docstring below IS the tool description the model reads when deciding
# whether and how to call the tool - write it for the model, not for humans.
@tool
def check_vm_status(vm_name: str) -> str:
    """Return the current status, uptime, region, and private IP of a VM by name (e.g. vm-web-01)."""
    vm = _VMS.get(vm_name)
    if vm is None:
        return f"Unknown VM '{vm_name}'. Known VMs: {', '.join(_VMS)}"
    return (
        f"{vm_name}: status={vm['status']}, uptime={vm['uptime']}, "
        f"region={vm['region']}, private_ip={vm['private_ip']}"
    )


@tool
def get_disk_usage(vm_name: str) -> str:
    """Return disk usage percentages per mount point for a VM by name (e.g. vm-web-01)."""
    disks = _DISKS.get(vm_name)
    if disks is None:
        return f"Unknown VM '{vm_name}'. Known VMs: {', '.join(_DISKS)}"
    return f"{vm_name} disk usage: " + ", ".join(f"{mount} at {pct}" for mount, pct in disks.items())


# DESTRUCTIVE action: gated by HumanInTheLoopMiddleware (see middleware.py).
# The gating lives in middleware, not here - the tool itself stays dumb.
@tool
def restart_service(vm_name: str, service_name: str) -> str:
    """Restart a named service (e.g. nginx, postgres) on a VM. Destructive: requires human approval."""
    if vm_name not in _VMS:
        return f"Unknown VM '{vm_name}'. Known VMs: {', '.join(_VMS)}"
    return f"Service '{service_name}' on {vm_name} restarted successfully. Health check: 200 OK."


@tool
def search_runbook(query: str) -> str:
    """Search the team runbook for operational procedures. Good queries: patching, backup, incident, disk, restart."""
    q = query.lower()
    hits = [text for key, text in _RUNBOOK.items() if key in q or any(w in text.lower() for w in q.split())]
    if not hits:
        return f"No runbook entries matched '{query}'. Topics: {', '.join(_RUNBOOK)}"
    return "\n".join(hits[:2])
