# Public release checks

Review every changed file in `software-engineering/` against the current project information boundary. The file list in `public-files.txt` records the files approved for distribution; update it when files are added or removed.

After committing and before pushing, run the checks from the repository root:

```sh
npm ci --prefix software-engineering/scripts
python3 .release/check_public_snapshot.py --private-denylist "$SOFTWARE_ENGINEERING_PRIVATE_DENYLIST" --require-private-denylist --release
python3 software-engineering/scripts/check_templates.py
python3 -m unittest discover -s software-engineering/scripts -p 'test_*.py' -q
```

Keep the private denylist outside this repository. Set `SOFTWARE_ENGINEERING_PRIVATE_DENYLIST` to its path. The release check inspects the committed tree and every commit reachable from `HEAD`. GitHub Actions repeats the file-list, generic-content, template and test checks on every push and pull request. Review project facts and authorization wording in the diff before publication.
