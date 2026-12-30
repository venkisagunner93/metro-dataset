# metro-dataset

Training data for the models in [metro-game](https://github.com/venkisagunner93/metro-game). Each file is a JSON list of rows.

| | One row | Format | Save finished files in |
|---|---|---|---|
| Household | one home in one month | `formats/household.schema.json` | `data/household/` |
| Business | one store or factory in one month | `formats/business.schema.json` | `data/business/` |

The education format is being changed and will be added when it is final.

- `formats/*.schema.json`: every cell, what it means, its unit and its range. The cells under `labels` are the answers.
- `formats/*.blank.json`: the empty shape of a row, answers left `null`.
- `formats/allowed-names.json`: every name a file may use, spelled exactly like this. `offers` says what each store and factory sells, buys and hires. `cannotBeKept` lists what can't be stored, so its `inStock` is `null`.

## Check a file

```
python3 formats/check.py data/business/FILE.json
```

It needs only Python 3 and lists missing cells, unknown names and numbers out of range. A file is ready when it says "No mistakes found."

## Saving files

- Give each new version a new name, such as `business-v5.json`. Don't change an old one.
- GitHub refuses files over 100 MB. Split a bigger one.
