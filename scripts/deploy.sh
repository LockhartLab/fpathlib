# Full release: build docs, bump+push the patch tag, build and upload to
# PyPI, then build and upload to conda (lockhartlab org). Order matters --
# tag.sh must run before pypi.sh so that HEAD is exactly on the new tag
# (clean release, no .devN) when pypi.sh builds, and conda.sh must run
# after pypi.sh since it packages what was just published to PyPI.
# For an interim dev release without cutting a tag, run
# `source scripts/pypi.sh dev` directly instead of this script.
set -e

# Pre-flight: check that the PyPI and conda uploads can run *before*
# tag.sh pushes a tag, so a version is never tagged without a release.
if ! python3 -c "import build" 2>/dev/null || ! command -v twine >/dev/null; then
  echo "pre-flight: 'python3' has no 'build' module or 'twine' is not on PATH"
  return 1
fi
if ! micromamba run -n fpathlib-build anaconda --at anaconda.org whoami </dev/null 2>&1 | grep -q "^Username:"; then
  echo "pre-flight: not logged in to anaconda.org; run in a terminal:"
  echo "  micromamba run -n fpathlib-build anaconda login --at anaconda.org"
  return 1
fi

source scripts/docs.sh
source scripts/tag.sh "patch"
source scripts/pypi.sh
source scripts/conda.sh
