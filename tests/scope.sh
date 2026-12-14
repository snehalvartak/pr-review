#!/bin/sh
set -eu
helper=$(cd "$(dirname "$0")/../skills/pr-review" && pwd)/scope.py
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
cd "$scratch"
git init -q
git config user.name fixture
git config user.email fixture@example.invalid
mkdir -p app/private private app/docs
echo initial > app/private/tracked
echo base > normal
git add .
git commit -qm base
base=$(git rev-parse HEAD)
git branch other
echo left > normal
git commit -qam left
left=$(git rev-parse HEAD)
git checkout -q other
echo right > normal
git commit -qam right
printf 'private/\n/docs/\n*.key\n' > .prreviewignore
echo confidential > app/private/tracked
echo hidden > private/new
echo hidden > app/api.key
echo visible > app/docs/file
echo staged > staged
git add staged
echo changed > normal
index=$(git hash-object .git/index)
trees=$(python3 "$helper")
set -- $trees
test "$3" = 3
test "$(git hash-object .git/index)" = "$index"
test "$(git show "$2:normal")" = changed
test "$(git show "$2:staged")" = staged
test "$(git show "$2:app/docs/file")" = visible
for tree in "$1" "$2"; do
    if git ls-tree -r --name-only "$tree" | grep -E 'private/|api.key'; then exit 1; fi
done
for file in app/private/tracked private/new; do
    if git cat-file -e "$(git hash-object "$file")" 2>/dev/null; then exit 1; fi
done
python3 "$helper" > "$scratch/.git/first" &
pid=$!
python3 "$helper" > "$scratch/.git/second"
wait "$pid"
cmp .git/first .git/second
set -- $(python3 "$helper" "$left...HEAD")
test "$(git show "$1:normal")" = base
test "$(git show "$2:normal")" = right
test "$(git ls-tree "$1" app/private/tracked)" = ""
set -- $(python3 "$helper" "$left..HEAD")
test "$(git show "$1:normal")" = left
mkdir unborn
cd unborn
git init -q
echo new > file
set -- $(python3 "$helper")
test "$(git show "$2:file")" = new
echo "Scope checks passed"
