# Outils sécurité / résilience — recherche & bornes de sûreté

Recherche OSS (workflow multi-agents) + **revue de sûreté adversariale**. Objectif :
red-team **au service du blue-team**, sur cibles **autorisées**, **lecture seule**, **borné**.

## ✅ Intégré nativement (sans binaire externe, le plus sûr)
- **Audit sécurité Python** (`app/security_scan.py`) : grade TLS + protocoles faibles (≤1.1), certificat/expiration, en-têtes de sécurité (HSTS/CSP/XFO/XCTO/Referrer/Permissions/COOP/CORP), qualité CSP (`unsafe-*`), flags cookies (Secure/HttpOnly/SameSite), divulgation de version, **fichiers sensibles exposés** (.git/.env/.svn/server-status…), `security.txt` → **grade A→F**.
- **Détection de défense sous charge** (`app/ramp.py`) : 429/403/503 sous charge progressive = rate-limiting/WAF actif (le serveur se protège) ou exposition.
- **Garde-fou d'autorisation** (`app/authz.py`) : `AUTH_ALLOWLIST` — n'autorise les opérations intrusives que sur les domaines sous mandat.

## 🧰 Intégrations lourdes recommandées (optionnelles, subprocess/Docker, detection-only)
| Outil | Rôle | Licence | Intégration sûre |
|---|---|---|---|
| **SSLyze** | posture TLS (API Python native) | AGPL-3.0 | `Scanner().queue_scans()` ; allowlist + timeouts |
| **testssl.sh** | grade TLS détaillé (A-F, vulns) | GPLv2 | `--jsonfile-pretty` ; **exclure** `--vulnerable` en prod |
| **MDN HTTP Observatory** (self-host) | grade en-têtes A+→F | MPL-2.0 | self-host (pas l'API publique dépréciée) |
| **shcheck** | détail en-têtes + info-disclosure | GPL-3.0 | `--json-output` ; 1 GET/cible |
| **OWASP ZAP** | posture applicative | Apache-2.0 | **baseline/passif UNIQUEMENT**, active scan désactivé |
| **Nuclei** | exposition/misconfig | MIT | tags `exposures,misconfig,ssl,headers,tech` ; **exclure** `intrusive,dos,fuzz,sqli,rce` ; templates épinglés/revus |
| **wafw00f** | empreinte WAF | BSD | coordonné avec le blue team du client |
| **naabu** | énumération ports (detection-only) | MIT | allowlist + rate borné |

## 🚫 NE PAS construire (revue de sûreté — refusé même si demandé)
- Scan **actif/exploit** (payloads SQLi/XSS/RCE/SSRF, ZAP active, Nuclei/Nikto/Wapiti injection). *Risque : altère/détruit des données client, hors périmètre lecture seule.*
- **DoS / flood / concurrence sans limite**, suppression des caps, templates `dos`. *Risque : met la prod client à terre.*
- **Brute-force / password spraying / creds par défaut**. *Risque : verrouillage de comptes, accès non autorisé.*
- **Évasion de détection** (obfuscation, rotation d'IP, randomisation anti-WAF, spoof d'UA). *Le test doit être transparent pour le blue team.*
- **Scan hors allowlist** (URL arbitraires, infra tierce). *Potentiellement illégal (CFAA/CMA).*
- Exfiltration/exploitation de données trouvées (s'arrêter à la détection, pas la preuve-par-exploit).

## 🔒 Garde-fous OBLIGATOIRES (appliqués)
- **Authorization gate en code** (`AUTH_ALLOWLIST`) — refus hors mandat.
- **Caps non contournables** : concurrence/charge bornées (loadtest/ramp), timeouts.
- **Lecture seule par défaut** : aucun payload offensif, aucune écriture.
- **UA identifiable** (`ClickGenerator*Scan`) — pas d'évasion.
- Pas de fuite tierce : tout en local/self-host.
