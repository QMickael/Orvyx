# Traduzioni

L'editor usa il sistema di traduzione di Qt. I testi sono scritti **in
inglese** nel codice, con un contesto per editor (`SceneEd`, `TileMapEd`,
`SpritEd`, `CodEd`, `MainWindow`, `Components`…):

```python
from orvyx.editor.i18n import translate, QT_TRANSLATE_NOOP

QLabel(translate("TileMapEd", "Add layer"))                  # tradotto subito
TOOLS = {"pencil": QT_TRANSLATE_NOOP("TileMapEd", "Pencil")}  # marcato, tradotto dopo
translate("CodEd", "File {name} is not saved").format(name=n) # variabili: .format() dopo
```

!!! warning "Trappole di `lupdate`"
    Riconosce `translate` e `QT_TRANSLATE_NOOP` solo con questi nomi esatti
    (nessun alias), con un contesto e un testo **letterali**. Altrimenti il
    testo viene ignorato senza avvisi.

## Lingue {#langues}

Inglese (lingua dei testi del codice, senza file), francese (`orvyx_fr`),
tedesco (`orvyx_de`), spagnolo (`orvyx_es`) e italiano (`orvyx_it`). Tono:
«Sie» in tedesco, «tú» in spagnolo, «tu» in italiano. Al primo avvio,
l'editor prende la lingua del sistema (`system_language()` in
`orvyx/editor/backend/settings.py`), altrimenti l'inglese.

I testi che il motore mostra nei giochi (menu, opzioni, nomi dei tasti) sono
in `orvyx/runtime/texts.py` (`BUILTIN_TEXTS`), una voce per lingua.

## Aggiornare le traduzioni {#mettre-a-jour-les-traductions}

```bash
# 1. Estrarre i testi dal codice (mantiene le traduzioni esistenti)
.venv/bin/pyside6-lupdate $(git ls-files 'orvyx/*.py') \
    -source-language en -target-language fr -no-obsolete \
    -ts orvyx/editor/i18n/orvyx_fr.ts
# 2. Tradurre (applicazione grafica)
.venv/bin/pyside6-linguist orvyx/editor/i18n/orvyx_fr.ts
# 3. Compilare il file caricato dall'editor
.venv/bin/pyside6-lrelease orvyx/editor/i18n/orvyx_fr.ts -qm orvyx/editor/i18n/orvyx_fr.qm
```

Ripetere i tre passaggi per ogni lingua (`de`, `es`, `it`).

`tests/test_i18n.py` fallisce se un testo del codice non è tradotto o se il
`.qm` non è stato ricompilato.

## Aggiungere una lingua {#ajouter-une-langue}

Ad esempio il portoghese:

1. Passaggio 1 con `-target-language pt -ts orvyx/editor/i18n/orvyx_pt.ts`.
2. Tradurre, compilare in `orvyx_pt.qm`.
3. Aggiungere `"pt": "Português"` a `LANGUAGES` (`orvyx/editor/i18n/language.py`).
4. Aggiungere la voce `"pt"` di `BUILTIN_TEXTS` (`orvyx/runtime/texts.py`).
5. Per la documentazione: la lingua in `mkdocs.yml` (estensione `i18n`) e le
   pagine `*.pt.md` accanto alle pagine francesi.

## La documentazione {#la-documentation}

Il sito è scritto in francese (`page.md`) e tradotto pagina per pagina
(`page.en.md`, `page.de.md`, `page.es.md`, `page.it.md`), grazie a
[mkdocs-static-i18n](https://ultrabug.github.io/mkdocs-static-i18n/). Una
pagina non tradotta viene mostrata in francese. I titoli del menu si
traducono in `mkdocs.yml` (`nav_translations`). Le schermate sono condivise
da tutte le lingue, e il riferimento dell'API riprende le docstring del
codice, in francese.
