
## mixed/diff.patch

Expect one Flow diagram for the hidden-user branch and a linked Shape
row for the name change and missing field on the hidden path. Check
both effects together. Count one analyzed file if the check completes.
If it fails and the fallback cannot finish, expect PARTIAL, zero analyzed
and one unverified file with a reason.

Run `sh tests/scope.sh` for automated Git snapshot checks.
