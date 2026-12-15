"""Short cross-process gate for Modrinth capture publication and result reads.

Lock order: publisher's per-record lock -> this gate -> identity reads and
publication. No network, research-write, coordinator or scheduler lock may be
acquired while this gate is held. Readers may already own a research lock, but
must release this gate before acquiring one.
"""
from __future__ import annotations
import contextlib,sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import nvidia_mcp
PATH=ROOT/'.cache/agent/rights-state-publication.lock'


@contextlib.contextmanager
def hold(wait=30):
    if not isinstance(wait,(int,float)) or not 0<=wait<=60:raise ValueError('invalid_gate_wait')
    from nemotron_import_coordinator import require_project_path
    require_project_path(PATH)
    PATH.parent.mkdir(parents=True,exist_ok=True)
    require_project_path(PATH)
    with nvidia_mcp.file_lock(PATH,wait=wait):yield
