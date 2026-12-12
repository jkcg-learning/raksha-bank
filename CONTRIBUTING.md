# Contributing

Read the [application handoff](docs/HANDOFF.md) and [permission matrix](docs/PRODUCT.md) before proposing changes.

## Get the repository

```sh
git clone https://github.com/jkcg-learning/raksha-bank.git
cd raksha-bank
git switch -c docs/your-change
```

Use an account with repository access. Open a pull request against `main` in `jkcg-learning/raksha-bank`.

## Agree the work

Open or select a [GitHub issue](https://github.com/jkcg-learning/raksha-bank/issues). Describe the problem, smallest useful change, acceptance check, and non-goals. Record a decision of Do now, Defer, or Won't do; start after the owner accepts it.

Use Todo, In Progress, and Done if a delivery board is configured. Done means the change is merged and default-branch CI is green. The initial setup issue is tracked on the owner's existing delivery board; a dedicated Raksha Bank board has not been created.

## Check and submit

Run the [application checks](docs/HANDOFF.md#local-checks) for app changes. Documentation checks use only the Python 3.10+ standard library.

```sh
python3 scripts/check_docs.py
git diff --check
```

Keep changes focused. Confirm that documentation labels unknowns honestly and that no API contract, successful deployment, or application capability is claimed before it exists.

Open a pull request and include both `Refs #N` and `Fixes #N`, replacing `N` with the issue number. Describe the resulting behavior or documentation improvement and the checks you ran. Wait for checks and owner review before merging. After merge, check CI on `main` before marking the work Done.

The [MIT license](LICENSE) applies to contributions. Submit only material you have the right to contribute. Do not add organizer documents unless redistribution is permitted, or copy code carrying incompatible terms.

## Sensitive information

Do not commit `.env` files, API keys, master-bank user tokens, game logins, network passwords, private organizer documents, or real banking/customer data. Use synthetic examples. Security reports belong in the private channel described in [SECURITY.md](SECURITY.md), not public bug issues.
