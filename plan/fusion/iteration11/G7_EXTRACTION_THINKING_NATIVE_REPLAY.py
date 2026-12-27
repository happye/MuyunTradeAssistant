"""Run the same frozen one-call experiment with the exact isolated fixed module.
The runtime supplies the secure native config, never cloned or printed.
"""
import hashlib
import importlib.util
import runpy
import sys
from pathlib import Path

if len(sys.argv) != 6 or sys.argv[1] != "--live-one":
    raise SystemExit("Usage: --live-one PATCHED_SOURCE ORIGINAL_PROBE FROZEN OUTPUT (new authorization required)")
source, original_probe, frozen, output = (Path(a).resolve() for a in sys.argv[2:])
# Same fixed production source bytes as the code submitted for integration.
assert hashlib.sha256(source.read_bytes()).hexdigest() == "f6dd92b83656dfa860962cedb49bebc88a91777019f35826998278cbe89dd17b"
sys.path.insert(0, str(Path.cwd()))
import src.core
qualified = "src.core.claim_llm_extractor"
spec = importlib.util.spec_from_file_location(qualified, source)
module = importlib.util.module_from_spec(spec)
sys.modules[qualified] = module
spec.loader.exec_module(module)
src.core.claim_llm_extractor = module
sys.argv = [str(original_probe), "--live-one", str(frozen), str(output)]
runpy.run_path(str(original_probe), run_name="__main__")
