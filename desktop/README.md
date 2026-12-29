# Wiz Q Desktop – Rust und Qt Quick

Diese Windows-Vorschau läuft neben dem klassischen Build. Das ZIP vollständig entpacken, Wiz Q 6 schließen und WizQDesktop.exe starten. Der Unterordner service gehört zur Anwendung. Die Vorschau verwendet das bestehende lokale Profil einschließlich der Spielzeitdaten. Für erste Tests empfiehlt sich ein separates Windows-Testkonto mit einem eingerichteten Profil.

## Umfang

- Rust verwaltet den Accountfilter, die Auswahl und bis zu 32 Aufträge. Starts erfolgen einzeln mit der im Profil eingestellten Pause nach jedem Abschluss. „Wartende entfernen“ lässt den aktuellen Start zu Ende laufen.
- Qt Quick stellt die virtualisierte Liste, den Quicklaunch für 1–8 leere Instanzen und die Darstellungseinstellungen bereit. „Aktiv“ zeigt die in dieser Desktop-Sitzung gestarteten Clients mit Region und PID. Spielzeiten sind eine Momentaufnahme beim Öffnen.
- Der kleine Qt/C++-Adapter verbindet QML und die Rust-Bibliothek im GUI-Thread. Er steuert den Prozess und den Timer. Die Ereignisse profile und complete kommen ausschließlich vom Dienst.
- Der lokale Python-Dienst verwendet die bestehenden Module für Profilzugriff, Tresor, Steam, Spielstart und Sitzungen. Die Kommunikation erfolgt über anonyme Prozess-Pipes. Das Masterpasswort wird direkt an den Dienst übergeben. Account-Zugangsdaten bleiben im bestehenden Backend.
- Neue Profile, Accountbearbeitung, Installationspfade, Fensterlayouts, Addons, Synchronisierung und Updates werden weiterhin im klassischen Launcher verwaltet. Die Vorschau führt die entsprechenden Hintergrundfunktionen des klassischen Launchers nicht aus. Sie hat keinen eigenen Auto-Updater.

## Windows-Build

Vorausgesetzt sind Windows x64, Visual Studio 2022 mit C++ und Windows SDK, Rust stable MSVC, CMake ab 3.22, Qt 6.8.x MSVC 2022 x64 mit bin im PATH sowie Python 3.12. Im Repository-Stamm in PowerShell ausführen.

```powershell
python -m pip install -r requirements-dev.txt
python -m pip install ./native
./desktop/build.ps1
```

Der Build erzeugt dist/WizQDesktop und prüft das Fenster mit einem synthetischen Profil. Für reine Rust-Tests genügt `cargo test --locked --manifest-path desktop/Cargo.toml`. Der Desktop ist von der Release-Pipeline der 6.0.7 getrennt.

## Manuelle Abnahme

1. Profilsperre mit geöffnetem klassischen Launcher prüfen. Danach den Desktop separat mit Windows-Schutz und einem Masterpasswort-Profil testen.
2. Accounts nach Name, Gruppe und Server filtern. Auswahl beim Filterwechsel prüfen. Darstellung ändern und neu öffnen.
3. Pro Region zuerst einen leeren Client starten. Zielserver und Sprache im Spiel prüfen, danach getrennt mit Steam testen. Vor einem Steam-Profilwechsel alle Clients der gemeinsamen Installation schließen.
4. Zwei Starts einreihen, einen wartenden Start abbrechen und anschließend die gespeicherte Spielzeit im klassischen Launcher kontrollieren.
5. Für den Leistungsvergleich Startzeit, Speicher, CPU im Leerlauf und Eingabeverzögerungen bei gleicher Accountzahl unter Windows messen.
