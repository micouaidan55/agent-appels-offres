import os

# L'interface charge `.env` à son import ; les tests ne doivent jamais utiliser la vraie clé.
os.environ["AGENT_AO_SANS_DOTENV"] = "1"
