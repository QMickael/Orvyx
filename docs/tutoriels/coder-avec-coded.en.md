# Coding with CodEd

**CodEd** is the Orvyx editor's code editor, designed for Python.

## The explorer {#lexplorateur}

On the left, the **Explorer** shows the folder of the open project. A click
opens a file; a right click creates a file or folder, renames, deletes or
copies the path. Open files are highlighted.

Without a project, **File → Open folder…** (++ctrl+k++ then ++ctrl+o++) lets
you work on any folder; **Close folder** goes back to the project.

## Writing code {#ecrire-du-code}

CodEd relies on [pyright](https://github.com/microsoft/pyright), which
analyzes the working folder (its state is shown in the status bar:
"LSP ✓ pyright"):

- **completion** as you type;
- **errors** underlined, with the message on hover;
- **hover help** on a name;
- **go to definition**: ++f12++.

The editor closes brackets and quotes automatically, comments or uncomments
the selection (++ctrl+slash++), and indents with ++tab++ / ++shift+tab++.

## Search, format {#rechercher-formater}

- ++ctrl+f++: find and replace (case, regular expressions);
- ++ctrl+shift+f++: format the file with [ruff](https://docs.astral.sh/ruff/)
  (also done on every save).

## The file outline {#la-structure-du-fichier}

The **File outline** panel (++ctrl+shift+o++) lists the classes, functions,
methods and constants of the file shown; a click moves the cursor there.
