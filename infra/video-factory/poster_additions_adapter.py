"""Read-only container shim for an exact new poster campaign, never the old one."""
import hashlib
from pathlib import Path
from poster_additions import SCOPES
from contract import digest
h = hashlib.sha256(Path(__file__).with_name('poster-topics-v1-contract.json').read_bytes()).hexdigest()
matched = [s for s in SCOPES.values() if s.CONTRACT_SHA256 == h]
if len(matched) != 1:
    raise ValueError('pt_addition_contract_checksum')
_scope = matched[0]
globals().update(vars(_scope))
validate = _scope.validate
diagnose = _scope.diagnose
validate_request = _scope.validate_request
template = _scope.template
contract_export = _scope.contract_export
