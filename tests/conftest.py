"""Configuration commune des tests Orvyx."""
import os

# Qt sans affichage : aucun test ne doit ouvrir de fenêtre
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
