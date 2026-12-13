# 6.0.7-beta.5

- Versionsbezogener EXE-Dateiname beim Auto-Update mit bestehender SHA256-Prüfung, Datensicherung und Rollback. Die Umbenennung greift bei Updates, die von Beta 5 oder neuer ausgeführt werden. Alte Verknüpfungen müssen ggf. angepasst werden.
- Steam-Autologin prüft vor der Eingabe erkennbare native Windows-Anmeldefelder (sichtbares leeres Username-Feld und Passwortfeld, Fokus im Username-Feld). Bei unbekannten oder gerenderten Spielfeldern wird keine Eingabe ausgelöst. Bestätigte manuelle Eingabe bleibt verfügbar.
- Windows-Smoke-Test für neuen Dateinamen und Rollback-Regressionstest ergänzt.
- Echte Wizard101-Maskenerkennung muss noch am Spiel geprüft werden. Keine Stable-Freigabe vor dieser Prüfung.
