# EasyScript VS Code Extension

A small local VS Code extension for **EasyScript (`.ez`)** files.

It provides:

* syntax highlighting for every EasyScript keyword (including `import` and
  `global`), built-in command, boolean, string/raw string, number, list,
  operator and `//` comment;
* Python-like indentation for `if` / `elseif` / `else`, loops and functions,
  with the required `:` block-header punctuation;
* support for imports, nested functions, default parameters, multi-line
  expressions, desktop GUIs and backtick raw text;
* `//` line-comment support;
* snippets for all block structures, imports, multi-line expressions, desktop
  GUIs, `global`, raw text and all 49 built-in commands;
* bracket/quote/backtick auto-closing and `.ez` file association.

Everything is declarative. There is no npm install or build step.

If you are replacing an existing copy, close VS Code first so the old files
are not locked while you remove/copy the folder.

---

## Install into your local `.vscode/extensions` folder

### Windows (PowerShell)

Run these commands from the root of this EasyScript project:

```powershell
$source = Join-Path (Get-Location) "vscode-extension"
$target = Join-Path $env:USERPROFILE ".vscode\extensions\easyscript.easyscript-language-1.3.0"
$oldTarget = Join-Path $env:USERPROFILE ".vscode\extensions\easyscript.easyscript-language-1.2.0"
$olderTarget = Join-Path $env:USERPROFILE ".vscode\extensions\easyscript.easyscript-language-1.1.0"
$oldestTarget = Join-Path $env:USERPROFILE ".vscode\extensions\easyscript.easyscript-language-1.0.0"

if (Test-Path -LiteralPath $target) {
    Remove-Item -LiteralPath $target -Recurse -Force
}
if (Test-Path -LiteralPath $oldTarget) {
    Remove-Item -LiteralPath $oldTarget -Recurse -Force
}
if (Test-Path -LiteralPath $olderTarget) {
    Remove-Item -LiteralPath $olderTarget -Recurse -Force
}
if (Test-Path -LiteralPath $oldestTarget) {
    Remove-Item -LiteralPath $oldestTarget -Recurse -Force
}
New-Item -ItemType Directory -Force -Path $target | Out-Null
Copy-Item -Path (Join-Path $source "*") -Destination $target -Recurse -Force
```

The finished folder must look like this:

```text
%USERPROFILE%\.vscode\extensions\easyscript.easyscript-language-1.3.0\
    package.json
    language-configuration.json
    README.md
    syntaxes\easyscript.tmLanguage.json
    snippets\easyscript.code-snippets
```

Do **not** copy the whole `vscode-extension` folder inside the target
directory. The `package.json` must sit directly in the versioned extension
folder.

### macOS / Linux

From the project root:

```bash
target="$HOME/.vscode/extensions/easyscript.easyscript-language-1.3.0"
old_target="$HOME/.vscode/extensions/easyscript.easyscript-language-1.2.0"
older_target="$HOME/.vscode/extensions/easyscript.easyscript-language-1.1.0"
oldest_target="$HOME/.vscode/extensions/easyscript.easyscript-language-1.0.0"
rm -rf "$target"
rm -rf "$old_target"
rm -rf "$older_target"
rm -rf "$oldest_target"
mkdir -p "$target"
cp -R vscode-extension/. "$target/"
```

VS Code Insiders uses `.vscode-insiders/extensions` instead of
`.vscode/extensions`.

### Reload VS Code

1. Restart VS Code, or run **Developer: Reload Window** from the Command
   Palette (`Ctrl+Shift+P` on Windows/Linux, `Cmd+Shift+P` on macOS).
2. Open any `.ez` file — for example `engine/test.ez`.
3. The language indicator in the bottom-right should read **EasyScript**.
   If it does not, click it and choose **EasyScript** manually.

To verify the files landed correctly:

```powershell
Get-ChildItem "$env:USERPROFILE\.vscode\extensions\easyscript.easyscript-language-1.3.0"
```

You should see `package.json`, `language-configuration.json`, `syntaxes\`,
`snippets\` and this README inside that folder.

---

## Using the snippets

Open a `.ez` file and start typing a snippet prefix, then press **Tab** or
**Ctrl+Space**. Useful prefixes include:

| Type this | You get |
| --- | --- |
| `if` / `ifelse` | an if block or a full if/elseif/else chain |
| `ifmulti` | an if header with a multi-line condition |
| `while` | a while loop |
| `repeat` | a counted `repeat N times:` loop |
| `foreach` | a `for each item in items:` loop |
| `function` / `functionret` | a function definition, with or without `give back` |
| `functiondefaults` | a multi-line function signature with a default parameter |
| `import` | a top-level `import "file.ez"` statement |
| `global` | a `global` statement for a function callback |
| `gui` | a complete desktop GUI starter with a page and an event function |
| `gui_start`, `ui_*` | GUI page, input, button, raw HTML and styling commands |
| `raw` | a backtick raw-text literal for CSS/HTML |
| `parens` | a parenthesized multi-line expression |
| `giveback`, `stop`, `skip` | return / loop-control statements |
| `set`, `constant` | variable and constant declarations |
| `say`, `ask`, `list` | output, input and list literals |
| `random`, `ask_number`, `range`, `join`, ... | every built-in command |

Every one of the 49 built-in commands has its own snippet; the snippet body
includes the command's arguments and its description appears in the suggestion
list. The `gui` snippet builds a complete small app in one go.

---

## Optional: test without copying

You can launch a temporary Extension Development Host instead:

```powershell
code --extensionDevelopmentPath="C:\full\path\to\vscode-extension"
```

or on macOS/Linux:

```bash
code --extensionDevelopmentPath="/full/path/to/vscode-extension"
```

A second VS Code window opens with the extension loaded. This is handy while
editing the extension itself, but the normal `.vscode/extensions` copy above
is what makes it available in your everyday VS Code windows.

---

## Troubleshooting

* **No colours/keywords:** run **Developer: Reload Window**, then confirm the
  language mode is EasyScript.
* **The extension does not appear:** check that `package.json` is directly at
  the root of the versioned folder in `.vscode/extensions`.
* **Folders nested by mistake:** if your target folder contains another
  `vscode-extension` folder, move the contents up one level (or re-run the
  copy commands above).
* **Snippets don't show:** place the cursor in an EasyScript file and press
  `Ctrl+Space`, or type a prefix such as `foreach` and press `Tab`.

---

## Keyword colours

Syntax-highlighting colours come from your active VS Code theme. `import` uses
the standard `keyword.control.import.easyscript` scope, so themes normally
colour it like `if` and `while` — purple in VS Code's default Dark+ and Dark
Modern themes.

If your theme gives `keyword.control` a different colour and you specifically
want import purple, add this to your **User** or **Workspace** settings
(`settings.json`):

```json
"editor.tokenColorCustomizations": {
  "textMateRules": [
    {
      "scope": "keyword.control.import.easyscript",
      "settings": {
        "foreground": "#C586C0"
      }
    }
  ]
}
```

Reload the window after changing token colours.

