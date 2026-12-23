# How the pictures were made

    python scripts/render_pictures.py /path/to/chrome-headless-shell

The text in a picture is exactly what the command printed. Only the colours are added, and lines
longer than 80 characters are broken, as a terminal does.

`one-rule-fits-light.png` and `one-rule-fits-dark.png`:

```sh
whichround examples/one.json
```

`no-rule-fits-light.png` and `no-rule-fits-dark.png`:

```sh
whichround examples/none.json; echo "exit code $?"
```

`next-invoice-light.png` and `next-invoice-dark.png`:

```sh
whichround examples/several.json | tail -n 11
```

`social-preview.png`, 1280 x 640, the output below the title:

```sh
whichround examples/one.json | head -n 4
```
