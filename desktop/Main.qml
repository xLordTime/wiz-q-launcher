import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtCore

ApplicationWindow {
    id: win
    visible: true
    title: "Wiz Q Launcher · Test 3"
    color: "#10141e"
    font.pixelSize: Math.min(17,win.setting("font_size",9)+5)
    flags: Qt.Window | (setting("launcher_keep_above",false) ? Qt.WindowStaysOnTopHint : 0)
    palette.text: "#edf2ff"
    palette.windowText: "#edf2ff"
    palette.base: "#20293a"
    palette.button: "#253045"
    palette.buttonText: "#edf2ff"
    palette.highlight: accent
    palette.highlightedText: "#10141e"
    Settings {
        id: prefs
        property bool expanded: false
        property int tone: 0
        property int motion: 150
        property bool dense: true
        property bool showTime: true
        property int region: 0
        property int language: 0
        property bool steam: false
        property int profileCount: -1
        property int count: 1
    }
    readonly property var colors: ["#71e6c1", "#98baff", "#cfadff", "#ffba76"]
    readonly property color accent: colors[prefs.tone] || colors[0]
    readonly property color muted: "#a6b2cb"
    property var statsData: ({active:"",days:[]})
    property var directory: []
    property var groups: []
    property var options: []
    property bool windowsUnlock: false
    function setting(key, fallback) {
        let o = options.find(item => item.key === key)
        return o ? o.value : fallback
    }
    readonly property int motion: setting("animations",true) && setting("performance","balanced") !== "eco" ? prefs.motion : 0
    readonly property bool full: prefs.expanded && ready && !locked
    function lockNow() {
        if (!ready || locked || switching || pending) return
        locked = true
        desktop.lockVault()
    }
    Timer {
        interval: 10000; repeat: true; running: win.ready && !win.locked && !win.switching && !win.pending
        onTriggered: {
            let limit = win.setting("lock_minutes",0)
            if (limit > 0 && desktop.idleMinutes() >= limit) win.lockNow()
        }
    }
    Shortcut { sequence: "Ctrl+L"; onActivated: win.lockNow() }
    function changeMode() {
        if (!ready || locked || switching) return
        prefs.expanded = !prefs.expanded
        if (!full && tab >= 6) tab = 0
    }
    minimumWidth: full ? 930 : 612
    minimumHeight: full ? 590 : 450
    width: full ? Math.min(Screen.width,1080) : 680
    height: full ? Math.min(Screen.height-70,720) : 518
    function manage(job) {
        if (!ready || locked || switching || pending) return
        switching = true
        desktop.manage(job,selection)
    }
    component ToolLink: ActionButton {
        required property string page
        enabled: win.ready && !win.pending
        onClicked: win.openTools(page)
    }
    property bool switching: false
    property bool initialized: false
    function openTools(page) {
        if (!ready || locked || switching || pending) return
        switching = true
        status = "Klassische Werkzeuge werden geöffnet …"
        desktop.tools(page, selection)
    }
    Shortcut { sequence: "F1"; onActivated: win.openTools("help") }
    Shortcut { sequence: "Ctrl+Shift+K"; onActivated: win.changeMode() }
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
            for (let key of ["windowsUnlock","directory","groups","options","clients","rows","selection","regions","languages","pending","status","ready","locked"])
                if (patch[key] !== undefined) win[key] = patch[key]
            if (patch.options && patch.options.length) {
                if (!win.initialized && win.full) {
                    const pageMap = {launch:0, accounts:6, playtime:7, addons:4, settings:8, help:4}
                    win.tab = pageMap[win.setting("launcher_startup_page","launch")] || 0
                }
                let initial = patch.options.find(s=>s.key==="quicklaunch_default_count")
                if (initial && prefs.profileCount !== initial.value) {
                    prefs.profileCount = initial.value
                    prefs.count = initial.value
                }
            }
            if (patch.stats) win.statsData = patch.stats
            if (patch.toolsVisible) win.hide()
            if (patch.ready !== undefined) {
                win.initialized = true
                win.locked = false
                if (win.switching) {
                    win.switching = false
                    if (win.visible) return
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
        Behavior on scale { NumberAnimation { duration: win.motion / 2 } }
        background: Rectangle {
            radius: 8
            color: btn.primary ? win.accent : btn.hovered ? "#33425c" : "#222c40"
            border.color: btn.visualFocus ? "white" : "transparent"
            Behavior on color { ColorAnimation { duration: win.motion } }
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
            Caption { visible: win.width >= 680; text: "DESKTOP   /   TEST 3"; font.pixelSize: 11; font.letterSpacing: 1 }
            Item { Layout.fillWidth: true }
            Caption { text: win.pending ? win.pending + " im Startvorgang" : win.ready ? "Profil aktiv" : "Profil gesperrt" }
            ActionButton {
                text: "Sperren"; visible: win.ready && !win.locked; enabled: !win.pending
                onClicked: win.lockNow()
            }
            Rectangle { width: 8; height: 8; radius: 4; color: win.ready ? win.accent : "#ffba76" }
            ActionButton {
                text: win.ready ? (win.full ? "Kompaktansicht" : "Vollansicht") : "Profil einrichten"
                visible: win.initialized && !win.locked
                enabled: !win.pending
                onClicked: win.ready ? win.changeMode() : desktop.fullSetup()
            }
        }
        RowLayout {
            visible: !win.locked && !win.full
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
        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 18
            Rectangle {
                visible: win.full
                Layout.preferredWidth: 186
                Layout.fillHeight: true
                color: "#161f30"; radius: 12
                ColumnLayout {
                    anchors.fill: parent; anchors.margins: 12; spacing: 7
                    Caption { text: "ARBEITSBEREICH"; font.letterSpacing: 1; font.pixelSize: 11; Layout.bottomMargin: 6 }
                    Repeater {
                        model: [["Start",0],["Quicklaunch",1],["Aktiv ("+win.clients.length+")",2],["Accounts",6],["Spielzeit",7],["Einstellungen",8],["Darstellung",3],["Werkzeuge",4]]
                        ActionButton {
                            required property var modelData
                            text: modelData[0]; primary: win.tab === modelData[1]
                            Layout.fillWidth: true; onClicked: win.tab = modelData[1]
                        }
                    }
                    Item { Layout.fillHeight: true }
                    ToolLink { text: "Klassisch öffnen"; page: "launcher"; Layout.fillWidth: true }
                    ToolLink { text: "Hilfe  ·  F1"; page: "help"; Layout.fillWidth: true }
                }
            }
        StackLayout {
            id: pages
            Layout.fillWidth: true
            Layout.fillHeight: true
            currentIndex: win.locked ? 5 : win.tab
            onCurrentIndexChanged: if (win.motion) transitionIn.restart()
            NumberAnimation {
                id: transitionIn
                target: pages
                property: "opacity"
                from: 0.45
                to: 1
                duration: win.motion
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
                            Behavior on color { ColorAnimation { duration: win.motion } }
                        }
                        contentItem: RowLayout {
                            spacing: 12
                            Rectangle {
                                width: 14; height: 14; radius: 4
                                border.color: row.chosen ? win.accent : win.muted
                                color: row.chosen ? win.accent : "transparent"
                            }
                            Label {
                                text: (row.modelData.favorite ? "★  " : "") + row.modelData.name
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
                    ActionButton { text: "Verwalten"; enabled: win.ready && !win.pending; onClicked: { if (!win.full) win.changeMode(); win.tab = 6 } }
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
                Label { text: win.windowsUnlock ? "Windows-Konto" : "Masterpasswort"; font.bold: true }
                TextField {
                    id: pass
                    visible: !win.windowsUnlock
                    echoMode: TextInput.Password
                    Layout.fillWidth: true
                    onAccepted: if (text.length) { desktop.unlock(text); clear() }
                }
                ActionButton {
                    text: "Entsperren"; primary: true; enabled: win.windowsUnlock || pass.length > 0
                    onClicked: { desktop.unlock(pass.text); pass.clear() }
                }
                Item { Layout.fillHeight: true }
            }
            ColumnLayout {
                RowLayout {
                    Label { text: "Accountverwaltung"; font.pixelSize: 20; font.bold: true; Layout.fillWidth: true }
                    ToolLink { text: "+ Account"; page: "add" }
                    ToolLink { text: "Bearbeiten & sortieren"; page: "accounts" }
                }
                RowLayout {
                    TextField { id: newGroup; placeholderTextColor: win.muted; placeholderText: "Neue Gruppe"; maximumLength: 100; Layout.fillWidth: true }
                    ActionButton {
                        text: "Gruppe erstellen"; enabled: win.ready && !win.pending && newGroup.text.trim().length > 0
                        onClicked: { win.manage({action:"group",value:newGroup.text}); newGroup.clear() }
                    }
                    Switch { id: fav; text: "Nur Favoriten" }
                }
                ListView {
                    id: admin
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    spacing: 6
                    model: fav.checked ? win.directory.filter(a => a.favorite) : win.directory
                    ScrollBar.vertical: ScrollBar {}
                    delegate: Rectangle {
                        id: account
                        required property var modelData
                        width: admin.width - 14; height: 66; radius: 10; color: "#192130"
                        RowLayout {
                            anchors.fill: parent; anchors.margins: 10
                            enabled: win.ready && !win.pending
                            ActionButton {
                                text: account.modelData.favorite ? "★" : "☆"; primary: account.modelData.favorite
                                implicitWidth: 42; Accessible.name: "Favorit ändern"
                                onClicked: win.manage({action:"favorite",id:account.modelData.id})
                            }
                            TextField {
                                id: nickname; text: account.modelData.name; maximumLength: 100
                                Layout.fillWidth: true; Accessible.name: "Spitzname"
                            }
                            ActionButton {
                                text: "Speichern"; enabled: nickname.text.trim() !== "" && nickname.text !== account.modelData.name
                                onClicked: win.manage({action:"rename",id:account.modelData.id,value:nickname.text})
                            }
                            ComboBox {
                                Layout.preferredWidth: 180
                                model: ["Ohne Gruppe"].concat(win.groups.map(g=>g.name))
                                currentIndex: 1 + win.groups.findIndex(g=>g.id === account.modelData.groupId)
                                onActivated: win.manage({action:"move",id:account.modelData.id,value:currentIndex ? win.groups[currentIndex-1].id : ""})
                            }
                            Caption { text: account.modelData.region.toUpperCase(); color: win.accent }
                        }
                    }
                }
                ToolLink { text: "Startmethoden verwalten"; page: "methods" }
            }
            ColumnLayout {
                RowLayout {
                    Label { text: "Spielzeit pro Account"; font.pixelSize: 20; font.bold: true; Layout.fillWidth: true }
                    ActionButton { text: "Aktualisieren"; enabled: win.ready && !win.pending; onClicked: win.manage({action:"refresh"}) }
                    ToolLink { text: "Details & CSV"; page: "playtime" }
                }
                RowLayout {
                    Caption { text: "Aktiv in den letzten 24 h · " + win.statsData.active; color: win.accent; Layout.fillWidth: true }
                    Switch { id: daily; text: "Tagesübersicht" }
                }
                ListView {
                    id: history
                    visible: daily.checked
                    Layout.fillWidth: true; Layout.fillHeight: true; spacing: 6; clip: true
                    model: win.statsData.days
                    ScrollBar.vertical: ScrollBar {}
                    delegate: Rectangle {
                        required property var modelData
                        width: history.width - 14; height: 46; color: "#192130"; radius: 8
                        RowLayout {
                            anchors.fill: parent; anchors.margins: 12
                            Caption { text: modelData.date || "–"; Layout.fillWidth: true }
                            Caption { text: modelData.sessions + " Sitzungen" }
                            Caption { text: modelData.time; color: win.accent; Layout.preferredWidth: 100; horizontalAlignment: Text.AlignRight }
                        }
                    }
                }
                ListView {
                    id: stats
                    visible: !daily.checked
                    Layout.fillWidth: true; Layout.fillHeight: true; spacing: 8; clip: true
                    model: win.directory.slice().sort((a,b)=>b.seconds-a.seconds)
                    ScrollBar.vertical: ScrollBar {}
                    delegate: Rectangle {
                        id: stat
                        required property var modelData
                        width: stats.width - 14; height: 64; color: "#192130"; radius: 9
                        RowLayout {
                            anchors.fill: parent; anchors.margins: 14
                            Caption { text: stat.modelData.name; color: "white"; font.bold: true; Layout.fillWidth: true }
                            Caption { text: stat.modelData.sessions + " Sitzungen" }
                            Caption { text: stat.modelData.time; color: win.accent; Layout.preferredWidth: 110; horizontalAlignment: Text.AlignRight }
                        }
                        Rectangle {
                            height: 3; radius: 2; anchors.bottom: parent.bottom; color: win.accent
                            width: parent.width * stat.modelData.seconds / Math.max(1,stats.model[0]?.seconds || 0)
                        }
                    }
                }
            }
            ColumnLayout {
                RowLayout {
                    TextField { id: query; placeholderTextColor: win.muted; placeholderText: "Einstellung suchen"; Layout.fillWidth: true }
                    ComboBox {
                        id: categories; Layout.preferredWidth: 205
                        model: ["Alle Bereiche"].concat(win.options.map(o=>o.section).filter((x,i,a)=>a.indexOf(x)===i))
                    }
                    ToolLink { text: "Weitere Aktionen"; page: "settings" }
                }
                Caption { text: "Profiloptionen gelten je nach Funktion erst in den klassischen Werkzeugen oder beim nächsten Start."; wrapMode: Text.Wrap; Layout.fillWidth: true }
                ListView {
                    id: settingsList
                    Layout.fillWidth: true; Layout.fillHeight: true; spacing: 6; clip: true
                    ScrollBar.vertical: ScrollBar {}
                    model: win.options.filter(o=>(categories.currentIndex<=0 || categories.currentText===o.section) &&
                        (o.title+" "+o.section+" "+o.hint+" "+o.key).toLowerCase().includes(query.text.toLowerCase()))
                    delegate: Rectangle {
                        id: option
                        required property var modelData
                        width: settingsList.width - 14; height: Math.max(86, description.implicitHeight+24)
                        color: "#192130"; radius: 9
                        function save(v) { win.manage({action:"setting",key:modelData.key,value:v}) }
                        RowLayout {
                            anchors.fill: parent; anchors.margins: 12; spacing: 12
                            ColumnLayout {
                                id: description; Layout.fillWidth: true
                                Caption { text: option.modelData.title; color: "white"; font.bold: true; Layout.fillWidth: true; wrapMode: Text.Wrap }
                                Caption { text: option.modelData.hint; font.pixelSize: 12; Layout.fillWidth: true; wrapMode: Text.Wrap }
                            }
                            Loader {
                                Layout.preferredWidth: Math.min(290,option.width*0.46)
                                enabled: win.ready && !win.pending
                                sourceComponent: option.modelData.choices.length ? choice : typeof option.modelData.value === "boolean" ? toggle : field
                            }
                        }
                        Component {
                            id: choice
                            ComboBox {
                                model: option.modelData.labels
                                currentIndex: option.modelData.choices.indexOf(option.modelData.value)
                                onActivated: option.save(option.modelData.choices[currentIndex])
                            }
                        }
                        Component {
                            id: toggle
                            Switch { text: checked ? "Ein" : "Aus"; checked: option.modelData.value; onClicked: option.save(checked) }
                        }
                        Component {
                            id: field
                            RowLayout {
                                property bool numeric: typeof option.modelData.value === "number"
                                TextField {
                                    id: val; Layout.fillWidth: true; Layout.preferredWidth: 100
                                    text: String(option.modelData.value); selectByMouse: true
                                    validator: parent.numeric ? numberRange : null
                                    IntValidator { id: numberRange; bottom: option.modelData.low; top: option.modelData.high }
                                }
                                ActionButton {
                                    text: "OK"; enabled: val.acceptableInput && val.text !== String(option.modelData.value)
                                    onClicked: option.save(parent.numeric ? Number(val.text) : val.text)
                                }
                            }
                        }
                    }
                }
                RowLayout {
                    ActionButton { text: "Sicherung erstellen"; enabled: win.ready && !win.pending; onClicked: win.manage({action:"backup"}) }
                    ToolLink { text: "Updates"; page: "updates" }
                }
            }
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
