"""Dubai's method_audit.py on Aragón (constitution Part III check 4): its EA_LIB constant points at Dubai's machine;
here it is Aragón's AI library (KMT's game_files/ai_library, linked by link_game_files.sh).  Code unchanged otherwise.
    python method_audit_aragon.py <out json> <name>=<erp>[@<slider times>] ..."""
import sys
from pathlib import Path

import method_audit as M

M.EA_LIB = str(Path(__file__).resolve().parents[3] / "vendor/kuwait-f1-mod/game_files/ai_library/KMT_ai_library")
if __name__ == "__main__":
    M.main(*sys.argv[1:])
