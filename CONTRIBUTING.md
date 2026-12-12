# Contributing

Raksha Bank currently contains planning and collaboration documents. There is no app to run yet. Read the [brief summary](docs/HACKATHON.md) and [MVP plan](docs/PRODUCT.md) before proposing implementation.

## Get the repository

```sh
git clone https://github.com/jkcg-learning/raksha-bank.git
cd raksha-bank
git switch -c docs/your-change
```

If you do not have write access, fork the repository first, clone your fork instead, and open a pull request against `jkcg-learning/raksha-bank`.

## Agree the work

Open or select a [GitHub issue](https://github.com/jkcg-learning/raksha-bank/issues). Describe the problem, smallest useful change, acceptance check, and non-goals. Record a decision of Do now, Defer, or Won't do; start after the owner accepts it. The planning repository is ready for contributions now; application building waits until the team is on site with the full specification.

Use Todo, In Progress, and Done if a delivery board is configured. Done means the change is merged and default-branch CI is green. The initial setup issue is tracked on the owner's existing delivery board; a dedicated Raksha Bank board has not been created.

## Check and submit

Use Python 3.10+; the check uses only the standard library and installs nothing.

```sh
python3 scripts/check_docs.py
git diff --check
```

Keep changes focused. Confirm that documentation labels unknowns honestly and that no API contract, successful deployment, or application capability is claimed before it exists.

Open a pull request and include both `Refs #N` and `Fixes #N`, replacing `N` with the issue number. Describe the resulting behavior or documentation improvement and the checks you ran. Wait for checks and owner review before merging. After merge, check CI on `main` before marking the work Done.

The [MIT license](LICENSE) applies to contributions. Submit only material you have the right to contribute. Do not add organizer documents unless redistribution is permitted, or copy code carrying incompatible terms.

## Sensitive information

Do not commit `.env` files, API keys, master-bank user tokens, game logins, network passwords, private organizer documents, or real banking/customer data. Use synthetic examples. Security reports belong in the private channel described in [SECURITY.md](SECURITY.md), not public bug issues.

Application dependency installation, local development, tests, and deployment commands will be documented after the team confirms a stack. They are intentionally unavailable in this preparation-only repository.
