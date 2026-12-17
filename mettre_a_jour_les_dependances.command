#!/bin/sh
# Double-cliquer (macOS) ou lancer dans un terminal (Linux) pour mettre à jour
# les dépendances du serveur.
cd "$(dirname "$0")" || exit 1
if [ -x .venv/bin/python ]; then PY=.venv/bin/python
else
  echo "Installez d'abord le projet (MODE_D_EMPLOI.md, partie B)."
  printf '\nAppuyer sur Entrée pour fermer.'; read -r _
  exit 1
fi
"$PY" mettre_a_jour_les_dependances.py "$@"
code=$?
printf '\nAppuyer sur Entrée pour fermer.'; read -r _
exit $code
