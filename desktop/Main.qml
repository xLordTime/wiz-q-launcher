import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtCore

ApplicationWindow {
    id: win
    visible: true
    width: 680
    height: 518
    minimumWidth: 612
    minimumHeight: 450
    title: "Wiz Q Launcher · Test 2"
    color: "#10141e"
    font.pixelSize: 14
    palette.text: "#edf2ff"
    palette.windowText: "#edf2ff"
    palette.base: "#20293a"
    palette.button: "#253045"
    palette.buttonText: "#edf2ff"
    palette.highlight: accent
    palette.highlightedText: "#10141e"
    Settings {
        id: prefs
        property int tone: 0
        property int motion: 150
        property bool dense: true
        property bool showTime: true
        property int region: 0
        property int language: 0
        property bool steam: false
        property int count: 1
    }
    readonly property var colors: ["#71e6c1", "#98baff", "#cfadff", "#ffba76"]
    readonly property color accent: colors[prefs.tone] || colors[0]
    readonly property color muted: "#a6b2cb"
    property bool switching: false
    property bool initialized: false
    function openTools(page) {
        if (!ready || switching || pending) return
        switching = true
        status = "Vollansicht wird geöffnet …"
        desktop.tools(page, selection)
    }
    Shortcut { sequence: "F1"; onActivated: win.openTools("help") }
    Shortcut { sequence: "Ctrl+Shift+K"; onActivated: win.openTools("launcher") }
    property int tab: 0
    property bool ready: false
    property bool locked: false
    property var rows: []
    property var selection: []
    readonly property int selectedCount: selection.length
    property var clients: []
    property var regions: []
    property var languages: []
    property int pending: 0
    property string status: "Profil wird geladen …"
    onClosing: function(event) {
        if (switching) { event.accepted = false; return }
        if (pending > 0) {
            event.accepted = false
            desktop.action({op:"cancel"})
            if (pending > 0) status = "Start läuft noch. Danach erneut schließen."
            else event.accepted = true
        }
    }
    Connections {
        target: desktop
        function onChanged(patch) {
            for (let key of ["clients","rows","selection","regions","languages","pending","status","ready","locked"])
                if (patch[key] !== undefined) win[key] = patch[key]
            if (patch.toolsVisible) win.hide()
            if (patch.ready !== undefined) {
                win.initialized = true
                win.locked = false
                if (win.switching) {
                    win.switching = false
                    win.show()
                    win.raise()
                    win.requestActivate()
                }
            }
        }
    }
    component Caption: Label {
        color: win.muted
        textFormat: Text.PlainText
        elide: Text.ElideRight
    }
    component ActionButton: Button {
        id: btn
        property bool primary: false
        implicitHeight: 36
        implicitWidth: Math.max(70, contentItem.implicitWidth + 26)
        opacity: enabled ? 1 : 0.42
        scale: down ? 0.97 : 1
        Behavior on scale { NumberAnimation { duration: prefs.motion / 2 } }
        background: Rectangle {
            radius: 8
            color: btn.primary ? win.accent : btn.hovered ? "#33425c" : "#222c40"
            border.color: btn.visualFocus ? "white" : "transparent"
            Behavior on color { ColorAnimation { duration: prefs.motion } }
        }
        contentItem: Label {
            text: btn.text
            color: btn.primary ? "#10141e" : "#edf2ff"
            font.bold: true
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
        }
    }
    ColumnLayout {
        enabled: !win.switching
        anchors.fill: parent
        anchors.margins: 20
        spacing: 14
        RowLayout {
            spacing: 10
            Label { text: "WIZ Q"; font.pixelSize: 23; font.bold: true; color: win.accent }
            Caption { text: "DESKTOP   /   TEST 2"; font.pixelSize: 11; font.letterSpacing: 1 }
            Item { Layout.fillWidth: true }
            Caption { text: win.pending ? win.pending + " im Startvorgang" : win.ready ? "Profil aktiv" : "Profil gesperrt" }
            Rectangle { width: 8; height: 8; radius: 4; color: win.ready ? win.accent : "#ffba76" }
            ActionButton {
                text: win.ready ? "Vollansicht" : "Profil einrichten"
                visible: win.initialized && !win.locked
                enabled: !win.pending
                onClicked: win.ready ? win.openTools("launcher") : desktop.fullSetup()
            }
        }
        RowLayout {
            visible: !win.locked
            spacing: 6
            Repeater {
                model: ["Accounts", "Quicklaunch", "Aktiv (" + win.clients.length + ")", "Darstellung", "Werkzeuge"]
                ActionButton {
                    required property int index
                    required property string modelData
                    text: modelData
                    primary: win.tab === index
                    onClicked: win.tab = index
                    Layout.fillWidth: true
                }
            }
        }
        StackLayout {
            id: pages
            Layout.fillWidth: true
            Layout.fillHeight: true
            currentIndex: win.locked ? 5 : win.tab
            onCurrentIndexChanged: if (prefs.motion) transitionIn.restart()
            NumberAnimation {
                id: transitionIn
                target: pages
                property: "opacity"
                from: 0.45
                to: 1
                duration: prefs.motion
                easing.type: Easing.OutCubic
            }
            ColumnLayout {
                spacing: 10
                TextField {
                    placeholderText: "Name, Gruppe oder Region suchen"
                    placeholderTextColor: win.muted
                    Layout.fillWidth: true
                    enabled: win.ready
                    onTextEdited: desktop.action({op:"search", text:text})
                }
                ListView {
                    id: list
                    clip: true
                    Layout.fillHeight: true
                    Layout.fillWidth: true
                    spacing: 4
                    model: win.rows
                    ScrollBar.vertical: ScrollBar {}
                    Caption {
                        anchors.centerIn: parent
                        visible: !list.count
                        text: win.ready ? "Keine passenden Accounts" : "Kein Profil geöffnet"
                    }
                    delegate: ItemDelegate {
                        id: row
                        required property var modelData
                        width: list.width - 12
                        height: prefs.dense ? 38 : 54
                        readonly property bool chosen: win.selection.indexOf(modelData.id) >= 0
                        onClicked: desktop.action({op:"toggle", id:modelData.id})
                        Accessible.name: modelData.name
                        background: Rectangle {
                            radius: 7
                            color: row.chosen ? Qt.tint("#192231", Qt.alpha(win.accent,0.15)) : row.hovered ? "#243147" : "#192130"
                            border.color: row.visualFocus ? win.accent : "transparent"
                            Behavior on color { ColorAnimation { duration: prefs.motion } }
                        }
                        contentItem: RowLayout {
                            spacing: 12
                            Rectangle {
                                width: 14; height: 14; radius: 4
                                border.color: row.chosen ? win.accent : win.muted
                                color: row.chosen ? win.accent : "transparent"
                            }
                            Label {
                                text: row.modelData.name
                                textFormat: Text.PlainText
                                elide: Text.ElideRight
                                Layout.fillWidth: true
                                font.bold: true
                            }
                            Caption { text: row.modelData.group; Layout.maximumWidth: 100; visible: win.width > 600 }
                            Caption {
                                text: row.modelData.blocked ? "Startmethode prüfen" : row.modelData.steam ? "Steam" : "Direkt"
                                color: row.modelData.blocked ? "#ffba76" : win.muted
                                Layout.preferredWidth: row.modelData.blocked ? 152 : 56
                            }
                            Label { text: row.modelData.region.toUpperCase(); color: win.accent; Layout.preferredWidth: 30 }
                            Caption { text: row.modelData.time; visible: prefs.showTime; Layout.preferredWidth: 84 }
                        }
                    }
                }
                RowLayout {
                    Caption { text: win.selection.length + " ausgewählt"; Layout.fillWidth: true }
                    ActionButton { text: "Verwalten"; enabled: win.ready && !win.pending; onClicked: win.openTools("accounts") }
                    ActionButton { text: "Abwählen"; enabled: win.selection.length > 0; onClicked: desktop.action({op:"clear"}) }
                    ActionButton {
                        text: "Auswahl starten"; primary: true
                        enabled: win.ready && win.selection.length > 0
                        onClicked: desktop.action({op:"accounts"})
                    }
                }
            }
            ColumnLayout {
                enabled: win.ready
                GridLayout {
                    columns: 2
                    columnSpacing: 16
                    rowSpacing: 8
                    Caption { text: "Serverregion" }
                    Caption { text: "Spielsprache" }
                    ComboBox {
                        id: region
                        Layout.fillWidth: true
                        model: win.regions.map(r => r.toUpperCase())
                        currentIndex: prefs.region
                        onActivated: prefs.region = currentIndex
                    }
                    ComboBox {
                        id: language
                        Layout.fillWidth: true
                        model: win.languages.map(r => r ? r.toUpperCase() : "Profilstandard")
                        currentIndex: prefs.language
                        onActivated: prefs.language = currentIndex
                    }
                    Caption { text: "Instanzen" }
                    Caption { text: "Startmethode" }
                    SpinBox {
                        id: count
                        from: 1; to: 8
                        value: prefs.count
                        onValueModified: prefs.count = value
                    }
                    Switch { text: "Steam"; checked: prefs.steam; onToggled: prefs.steam = checked }
                }
                Item { Layout.fillHeight: true }
                Caption { text: "Verwendet die in Wiz Q 6 gespeicherte Installation der Region."; Layout.fillWidth: true }
                ActionButton {
                    primary: true
                    text: count.value === 1 ? "Leere Instanz starten" : count.value + " Instanzen starten"
                    Layout.fillWidth: true
                    onClicked: desktop.action({op:"quick", region:win.regions[region.currentIndex],
                        language:win.languages[language.currentIndex], count:count.value, steam:prefs.steam})
                }
            }
            ListView {
                id: running
                model: win.clients
                spacing: 5
                clip: true
                ScrollBar.vertical: ScrollBar {}
                Caption {
                    anchors.centerIn: parent
                    visible: !running.count
                    text: "Keine über diesen Desktop gestarteten Clients"
                }
                delegate: Rectangle {
                    required property var modelData
                    id: client
                    width: running.width - 12
                    height: prefs.dense ? 38 : 54
                    radius: 7
                    color: "#192130"
                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 12
                        anchors.rightMargin: 12
                        Rectangle { width: 7; height: 7; radius: 4; color: win.accent }
                        Caption { text: client.modelData.name; color: "white"; Layout.fillWidth: true }
                        Caption { text: client.modelData.region.toUpperCase(); color: win.accent }
                        Caption { text: "PID " + client.modelData.pid; Layout.preferredWidth: 100 }
                    }
                }
            }
            ColumnLayout {
                RowLayout {
                    Caption { text: "Akzentfarbe"; Layout.fillWidth: true }
                    Repeater {
                        model: win.colors
                        Button {
                            required property int index
                            required property string modelData
                            implicitWidth: 34; implicitHeight: 34
                            Accessible.name: ["Mint","Blau","Violett","Orange"][index]
                            onClicked: prefs.tone = index
                            background: Rectangle {
                                radius: 17; color: parent.modelData
                                border.width: prefs.tone === parent.index ? 3 : 0
                                border.color: "white"
                            }
                        }
                    }
                }
                RowLayout {
                    Caption { text: "Animationen"; Layout.fillWidth: true }
                    ComboBox {
                        model: ["Aus","Schnell","Sanft","Langsam"]
                        currentIndex: [0,80,150,240].indexOf(prefs.motion)
                        onActivated: prefs.motion = [0,80,150,240][currentIndex]
                    }
                }
                Switch { text: "Kompakte Accountliste"; checked: prefs.dense; onToggled: prefs.dense = checked }
                Switch { text: "Spielzeit anzeigen"; checked: prefs.showTime; onToggled: prefs.showTime = checked }
                Item { Layout.fillHeight: true }
            }
            ScrollView {
                id: toolsScroll
                clip: true
                contentWidth: availableWidth
                GridLayout {
                    width: toolsScroll.availableWidth
                    columns: 3
                    columnSpacing: 8
                    rowSpacing: 8
                    Repeater {
                        model: [
                            ["Account hinzufügen","add"],["Accounts & Gruppen","accounts"],["Startmethoden","methods"],
                            ["Fenster anordnen","windows"],["Spielzeit","playtime"],["Einstellungen","settings"],
                            ["Addons","addons"],["Stat Monitor","stats"],["Clips & Aufnahme","capture"],
                            ["Theme Creator","themes"],["Cloud-Sync","cloud"],["Updates","updates"],
                            ["Launch & Profile","launcher"],["Hilfe","help"]
                        ]
                        ActionButton {
                            required property var modelData
                            text: modelData[0]
                            Layout.fillWidth: true
                            Layout.preferredWidth: 1
                            implicitHeight: 44
                            enabled: win.ready && !win.pending
                            onClicked: win.openTools(modelData[1])
                        }
                    }
                }
            }
            ColumnLayout {
                Item { Layout.fillHeight: true }
                Label { text: "Masterpasswort"; font.bold: true }
                TextField {
                    id: pass
                    echoMode: TextInput.Password
                    Layout.fillWidth: true
                    onAccepted: if (text.length) { desktop.unlock(text); clear() }
                }
                ActionButton {
                    text: "Entsperren"; primary: true; enabled: pass.length > 0
                    onClicked: { desktop.unlock(pass.text); pass.clear() }
                }
                Item { Layout.fillHeight: true }
            }
        }
        Rectangle { Layout.fillWidth: true; height: 1; color: "#303b50" }
        RowLayout {
            Caption {
                text: win.status
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                maximumLineCount: 3
            }
            ActionButton {
                text: "Wartende entfernen"; visible: win.pending > 0
                onClicked: desktop.action({op:"cancel"})
            }
        }
    }
}
