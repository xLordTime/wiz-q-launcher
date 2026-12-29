# Wiz Q Desktop – Rust und Qt Quick

Diese Windows-Vorschau läuft neben dem klassischen Build. Das ZIP vollständig entpacken, Wiz Q 6 schließen und WizQDesktop.exe starten. Der Unterordner service gehört zur Anwendung. Die Vorschau verwendet das bestehende lokale Profil einschließlich der Spielzeitdaten. Für erste Tests empfiehlt sich ein separates Windows-Testkonto mit einem eingerichteten Profil.

## Umfang

- Rust verwaltet den Accountfilter, die Auswahl und bis zu 32 Aufträge. Starts erfolgen einzeln mit der im Profil eingestellten Pause nach jedem Abschluss. „Wartende entfernen“ lässt den aktuellen Start zu Ende laufen.
- Qt Quick stellt die virtualisierte Liste, den Quicklaunch für 1–8 leere Instanzen und die Darstellungseinstellungen bereit. „Aktiv“ zeigt die in dieser Desktop-Sitzung gestarteten Clients mit Region und PID. Spielzeiten sind eine Momentaufnahme beim Öffnen.
- Der kleine Qt/C++-Adapter verbindet QML und die Rust-Bibliothek im GUI-Thread. Er steuert den Prozess und den Timer. Die Ereignisse profile und complete kommen ausschließlich vom Dienst.
- WizQService.exe ist ein eigener Rust-Prozess. Er liest die Accountübersicht aus SQLite, prüft die Startaufträge und führt das Sitzungsprotokoll. Während des Spiels prüft er alle fünf Sekunden PID, Startzeit und Dateinamen. Ohne laufende Clients wartet der Dienst auf Nachrichten.
- WizQAdapter.exe verwendet den bestehenden Python-Code für die exklusive Profilsperre, Tresor, Steam, Spielstart und Autologin. Rust reicht das Masterpasswort über lokale Prozess-Pipes weiter. Die gespeicherten Spielpasswörter bleiben im Adapter. Der Dienst übernimmt das Profil erst nach erfolgreicher Entsperrung.
- Beim Wiederöffnen schließt der Dienst hinterlassene Sitzungen am letzten gespeicherten Zeitpunkt ab. Zeitabstände über 30 Sekunden werden ausgelassen. Bei einem Schreibfehler wird die Transaktion zurückgerollt und der Dienst beendet.
- Test 2 öffnet über „Vollansicht“ die bisherigen Qt-Widgets-Seiten von Wiz Q 6. „Werkzeuge“ führt direkt zu einzelnen Funktionen. F1 öffnet die Hilfe. Strg+Umschalt+K wechselt die Ansicht. Zum Einrichten eines neuen Profils die Vollansicht starten.
- Beide Ansichten verwenden dasselbe Profil. Während der Vollansicht pausiert der Rust-Dienst seine Sitzungsverwaltung. Die Vollansicht übernimmt die offenen Sitzungen und gibt sie beim Zurückwechseln zusammen mit der aktuellen Auswahl zurück. Während eines Starts erst das Ende der Warteschlange abwarten.
- Tray, globale Hotkeys, Discord, Addons und Cloud-Synchronisierung laufen in der Vollansicht. Clips benötigen externes FFmpeg. Testinstallationen manuell aktualisieren. Die Update-Seite bezieht sich auf den klassischen Launcher.

## Fehler beim Starten

- „Startmethode prüfen“ betrifft nur den markierten Account. Prüfe in Wiz Q 6 seine Region, den Steam-Modus und die zugeordnete Startmethode. Die Vorschau überschreibt fehlerhafte Zuordnungen nicht.
- Bei mehreren Starts bleiben die Anzahl der Fehler und der erste Fehler im Abschlussstatus erhalten. Eine neue Startserie setzt die Anzeige zurück.
- Der Dienst wartet bis zu 60 Sekunden auf die Antwort des Adapters beim Öffnen oder Entsperren. Für die Eingabe des Masterpassworts gibt es kein Zeitlimit. Ein Spielstart darf bis zu neun Minuten dauern, einschließlich Steam-Anmeldung und Wartezeit auf das Fenster. Bei einer Zeitüberschreitung beendet sich der Dienst und verwirft wartende Starts. Bereits gestartete Spiele bleiben geöffnet.

## Windows-Build

Vorausgesetzt sind Windows x64, Visual Studio 2022 mit C++ und Windows SDK, Rust stable MSVC, CMake ab 3.22, Qt 6.8.x MSVC 2022 x64 mit bin im PATH sowie Python 3.12. Im Repository-Stamm in PowerShell ausführen.

```powershell
python -m pip install -r requirements-dev.txt
python -m pip install ./native
./desktop/build.ps1
```

Der Build erzeugt dist/WizQDesktop und prüft das Fenster mit einem synthetischen Profil. Die Rust-Tests laufen mit `cargo test --locked --manifest-path desktop/Cargo.toml` und `cargo test --locked --manifest-path desktop/backend/Cargo.toml`. Der Pakettest verwendet ein isoliertes Testprofil mit Masterpasswort und prüft die Kompatibilität zum klassischen Launcher. Der Desktop ist von der Release-Pipeline der 6.0.7 getrennt.

## Manuelle Abnahme

1. Profilsperre mit geöffnetem klassischen Launcher prüfen. Danach den Desktop separat mit Windows-Schutz und einem Masterpasswort-Profil testen.
2. Accounts nach Name, Gruppe und Server filtern. Auswahl beim Filterwechsel prüfen. Darstellung ändern und neu öffnen.
3. Pro Region zuerst einen leeren Client starten. Zielserver und Sprache im Spiel prüfen, danach getrennt mit Steam testen. Vor einem Steam-Profilwechsel alle Clients der gemeinsamen Installation schließen.
4. Zwei Starts einreihen, einen wartenden Start abbrechen und anschließend die gespeicherte Spielzeit im klassischen Launcher kontrollieren.
5. Für den Leistungsvergleich Startzeit, Speicher, CPU im Leerlauf und Eingabeverzögerungen bei gleicher Accountzahl unter Windows messen.
