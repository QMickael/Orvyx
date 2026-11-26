"""``orvyx open`` : lance l'éditeur."""

def open_cmd():
    """Lance l'éditeur Orvyx."""
    print("🧩 Launching Orvyx Editor...")
    from orvyx.editor.main import main as editor_main
    editor_main()