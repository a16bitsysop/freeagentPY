# Changelog

## 0.6

### Fixed

- fixed oauth authorisation

## 0.5

### Added

- `py.typed` and full type annotations, so type checkers now check calls
  into `freeagent`. Before, the package was skipped as untyped.
- A `_version.pyi` stub for the generated `_version` module.

### Changed

- The minimum Python is now 3.10, which is what mypy checks.
- `freeagent.__all__` lists the public names, so `from freeagent import *`
  no longer exports the submodules.
- The toolchain is ruff, pylint and mypy; black is gone. CI runs
  `ruff format --check`, `ruff check`, `pylint`, `mypy` and pytest.

### Types

Runtime behaviour is unchanged; these only affect type checkers.

- `BankAccountAPI.get_id`, `get_id_by_name`, `get_paypal_id`,
  `get_first_id_by_type`, `get_first_paypal_id`, `get_primary_id` and
  `get_primary_url` return `str | None`, which they could already do.
- `BankAccountAPI.get_id_by_name` takes `account_type: str | None`.
- `BankAPI.add_attachment` and `BankAPI.attach_file_to_explanation` take
  `description: str | None`.
- `BankAPI.explain_list` takes `list[ExplanationPayload | UpdatePayload]`
  and `separator: str | None`.
- `CategoryAPI.get_nominal_code_id` and `CategoryAPI.get_nominal_name`
  take `int | str`.
- `FreeAgentBase.authenticate` types `save_token_cb` as
  `Callable[[Any], None]`.
- `utils.make_dataclass_from_dict` takes `field_types: dict[str, Any] | None`.
- The `BankAccountAPI.bank_accounts` and `CategoryAPI.categories` setters
  take `list[Any]`.
