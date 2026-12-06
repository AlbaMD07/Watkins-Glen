# source tools/wglen/env.sh   (from the repo root): the Kuwait toolchain on the path, Watkins Glen's build.json
export PYTHONPATH="$PWD/vendor/kuwait-f1-mod/tools/egoformats:$PWD/vendor/kuwait-f1-mod/tools/package:$PWD/vendor/kuwait-f1-mod/tools/acformats:$PWD/vendor/kuwait-f1-mod/tools/terraingen:$PWD/vendor/kuwait-f1-mod/tools/audit/community:$PWD/tools/wglen"
export KMT="$PWD/vendor/kuwait-f1-mod"   # the tools that run with -I find acformats / trackgen through $KMT
export TRACK_JSON="$PWD/tracks/watkins_glen/build.json"   # build code watkins; ship code watkins_glen
PY="$PWD/vendor/kuwait-f1-mod/.venv/bin/python"
# KMT's zstd frame cache (vendor/kuwait-f1-mod/docs/FAST_BUILDS.md): level-19 frames kept under the hash of what they
# hold, so unchanged AI tables, textures and buffers are not compressed again by every step; byte-identical output
export ERP_ZSTD_CACHE="$PWD/work/zstd_cache"
