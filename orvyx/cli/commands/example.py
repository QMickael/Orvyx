"""``orvyx example`` : liste les exemples livrés, ou en copie un pour y travailler."""

import sys

from orvyx.core.examples import copy_example, list_examples


def example_cmd(name: str | None = None, destination: str = ".") -> None:
    """Sans ``name`` : liste les exemples. Avec : copie l'exemple ``name`` dans
    ``destination`` (le dossier courant par défaut). Sort avec le code 1 si
    l'exemple n'existe pas ou si la copie échoue."""
    examples = list_examples()
    if not name:
        for example in examples:
            print(f"{example.name:<12} {example.title} — {example.description}")
        return
    try:
        target = copy_example(name, destination)
    except KeyError:
        names = ", ".join(e.name for e in examples)
        print(f"Erreur : pas d'exemple « {name} » (exemples : {names})")
        sys.exit(1)
    except OSError as e:
        print(f"Erreur : copie impossible ({e})")
        sys.exit(1)
    print(f"Exemple copié dans {target}")
    print(f"Pour le lancer : orvyx run \"{target}\"")
