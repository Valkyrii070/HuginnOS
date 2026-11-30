import QtQuick

// Godot Manager, "the shelf": your projects first (each opens in the Godot it was made with), then the versions on
// this computer (one is the default: what Code and the godot command use), then every version Godot has released to
// download, standard or .NET. Each download is checked against Godot's own checksums before it's kept.
GlassWindow {
    id: win
    objectName: "godotWin"
    title: "Godot Manager"; width: 980; height: 680; minimumWidth: 760; minimumHeight: 480; glow: "left"; sidebarWidth: 200; padTop: 60; padBottom: 14
    property string page: "projects"
    property var menuFor: null                          // a project's "Open With…" list, open
    dropOpens: true
    dropLabel: "Drop to add the project"
    openDropped: function (paths) { for (var i = 0; i < paths.length; i++) Backend.addProject(paths[i]) }
    Connections { target: Backend; function onSaid(msg, bad) { toast.say(msg, bad) } }
    function mb(n) { return n > 0 ? Math.round(n / 1048576) + " MB" : "" }

    sidebar: [
        SideTitle { text: "GODOT" },
        SideItem { objectName: "page-projects"; icon: "folder"; text: "Projects"; selected: win.page === "projects"; onClicked: win.page = "projects" },
        SideItem { objectName: "page-installed"; icon: "check"; text: "Installed"; selected: win.page === "installed"; onClicked: win.page = "installed" },
        SideItem { objectName: "page-download"; icon: "download"; text: "Download"; selected: win.page === "download"; onClicked: win.page = "download" }
    ]
    islands: [
        Island { anchors { right: parent.right; rightMargin: win.liftRight } y: win.topY
            Seg { visible: win.page === "projects"; icon: "plus"; text: "Add a Project…"
                onClicked: Picker.openFolder("A Godot project's folder", function (paths) { if (paths.length) Backend.addProject(paths[0]) }) }
            Seg { visible: win.page === "download"; text: "Previews"; on: Backend.showPreviews; onClicked: Backend.setShowPreviews(!Backend.showPreviews) }
            Seg { visible: win.page === "download"; icon: "refresh"; text: Backend.listing ? "Looking…" : "Refresh"; onClicked: Backend.refresh() } },
        Toast { id: toast; anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 22 } }
    ]

    // ---------------------------------------------------------------- projects
    Flickable { id: projPage; objectName: "projects"; visible: win.page === "projects"; anchors.fill: parent; anchors.rightMargin: 14; contentHeight: projCol.height + 20; clip: true
        Column { id: projCol; width: parent.width; spacing: 8
            Label { visible: Backend.projects.length === 0; width: parent.width; topPadding: 40; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap; secondary: true
                text: Backend.installedList.length === 0 ? "Start with Download: pick a Godot version. Projects you make or open in Godot show up here."
                                                         : "Projects you make or open in Godot show up here. Add a Project… or drop a project's folder here for one made elsewhere." }
            Repeater { model: Backend.projects
                Rectangle { id: card; required property var modelData; objectName: "project-" + modelData.name
                    width: projCol.width; height: 72; radius: 16; color: hit.containsMouse ? Theme.t.hover : Theme.t.group; border.width: 1; border.color: Theme.t.islandLine
                    MouseArea { id: hit; anchors.fill: parent; hoverEnabled: true; acceptedButtons: Qt.LeftButton | Qt.RightButton
                        onClicked: function (m) { if (m.button === Qt.RightButton) win.menuFor = card.modelData; else Backend.openProject(card.modelData.path) } }
                    Rectangle { x: 14; anchors.verticalCenter: parent.verticalCenter; width: 44; height: 44; radius: 12; color: Theme.t.island; clip: true
                        Image { anchors.fill: parent; anchors.margins: 4; visible: card.modelData.icon !== ""; source: card.modelData.icon; sourceSize: Qt.size(80, 80); fillMode: Image.PreserveAspectFit; asynchronous: true }
                        Glyph { anchors.centerIn: parent; visible: card.modelData.icon === ""; name: "gamepad"; ink: Theme.t.accent } }
                    Column { x: 72; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 72 - 260; spacing: 3
                        Label { width: parent.width; text: card.modelData.name; font.pixelSize: 15; font.weight: Font.DemiBold; elide: Text.ElideRight }
                        Label { width: parent.width; text: card.modelData.path; font.pixelSize: 11; secondary: true; elide: Text.ElideMiddle } }
                    Column { anchors { right: openBtn.left; rightMargin: 12; verticalCenter: parent.verticalCenter } spacing: 2
                        Label { anchors.right: parent.right; text: "Godot " + card.modelData.godotVersion + (card.modelData.dotnet ? " · C#" : ""); font.pixelSize: 12 }
                        Label { anchors.right: parent.right; font.pixelSize: 11; color: card.modelData.opensWith === "" ? Theme.t.danger : Theme.t.text_secondary
                            text: card.modelData.opensWith === "" ? "Not installed" : "Opens in " + card.modelData.opensWithName } }
                    Btn { id: openBtn; anchors { right: parent.right; rightMargin: 14; verticalCenter: parent.verticalCenter } primary: card.modelData.opensWith !== ""
                        text: card.modelData.opensWith !== "" ? "Open" : "Get It"
                        onClicked: if (card.modelData.opensWith !== "") Backend.openProject(card.modelData.path); else win.page = "download" } } } } }

    // ---------------------------------------------------------------- installed
    Flickable { objectName: "installed"; visible: win.page === "installed"; anchors.fill: parent; anchors.rightMargin: 14; contentHeight: instCol.height + 20; clip: true
        Column { id: instCol; width: parent.width; spacing: 8
            Label { visible: Backend.installedList.length === 0; width: parent.width; topPadding: 40; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap; secondary: true
                text: "No Godot here yet. Download has every version Godot has released." }
            Repeater { model: Backend.installedList
                Rectangle { id: ver; required property var modelData; objectName: "installed-" + modelData.id
                    width: instCol.width; height: 64; radius: 16; color: Theme.t.group; border.width: modelData.isDefault ? 1.5 : 1; border.color: modelData.isDefault ? Theme.t.accent : Theme.t.islandLine
                    Column { x: 18; anchors.verticalCenter: parent.verticalCenter; spacing: 3
                        Row { spacing: 8
                            Label { text: "Godot " + ver.modelData.name + (ver.modelData.edition === "dotnet" ? " .NET" : ""); font.pixelSize: 15; font.weight: Font.DemiBold }
                            Rectangle { visible: ver.modelData.isDefault; width: dl.width + 14; height: 20; radius: 10; color: Theme.t.accent; anchors.verticalCenter: parent.verticalCenter
                                Label { id: dl; anchors.centerIn: parent; text: "Default"; font.pixelSize: 11; color: Theme.t.onAccent } } }
                        Label { font.pixelSize: 11; secondary: true
                            text: (ver.modelData.stable ? "Stable" : "Preview") + " · " + (ver.modelData.templates ? "export templates in place" : "no export templates yet") } }
                    Row { anchors { right: parent.right; rightMargin: 14; verticalCenter: parent.verticalCenter } spacing: 6
                        Btn { visible: !ver.modelData.templates; text: ver.modelData.busy >= 0 ? Math.round(ver.modelData.busy * 100) + "%" : "Export Templates"
                            onClicked: if (ver.modelData.busy < 0) Backend.installTemplates(ver.modelData.id); else Backend.cancel("templates:" + ver.modelData.id) }
                        Btn { visible: !ver.modelData.isDefault; text: "Make Default"; onClicked: Backend.makeDefault(ver.modelData.id) }
                        Btn { text: "Remove"; danger: true; onClicked: Backend.remove(ver.modelData.id) }
                        Btn { primary: true; text: "Open"; onClicked: Backend.launch(ver.modelData.id) } } } } } }

    // ---------------------------------------------------------------- download
    Flickable { objectName: "download"; visible: win.page === "download"; anchors.fill: parent; anchors.rightMargin: 14; contentHeight: dlCol.height + 20; clip: true
        Column { id: dlCol; width: parent.width; spacing: 6
            Label { visible: Backend.listProblem !== ""; width: parent.width; wrapMode: Text.WordWrap; color: Theme.t.danger; font.pixelSize: 12; text: Backend.listProblem }
            Label { visible: Backend.releases.length === 0 && Backend.listProblem === ""; width: parent.width; topPadding: 40; horizontalAlignment: Text.AlignHCenter; secondary: true
                text: Backend.listing ? "Asking Godot which versions there are…" : "" }
            Label { visible: Backend.releases.length > 0; width: parent.width; wrapMode: Text.WordWrap; secondary: true; font.pixelSize: 11; bottomPadding: 4
                text: "Official builds from Godot, for " + (Backend.cpu === "arm64" ? "ARM" : "Intel and AMD") + " processors. .NET is for projects written in C#. Each download is checked against Godot's checksums." }
            Repeater { model: Backend.releases
                Rectangle { id: rel; required property var modelData; objectName: "release-" + modelData.tag
                    width: dlCol.width; height: 56; radius: 14; color: Theme.t.group; border.width: 1; border.color: Theme.t.islandLine
                    Column { x: 18; anchors.verticalCenter: parent.verticalCenter; spacing: 2
                        Label { text: "Godot " + rel.modelData.name; font.pixelSize: 14; font.weight: Font.DemiBold }
                        Label { text: (rel.modelData.stable ? "Stable" : "Preview: for trying out, not for projects you care about") + (rel.modelData.date ? " · " + rel.modelData.date : ""); font.pixelSize: 11; secondary: true } }
                    Row { anchors { right: parent.right; rightMargin: 14; verticalCenter: parent.verticalCenter } spacing: 6
                        Repeater { model: rel.modelData.editions
                            Btn { required property var modelData; objectName: "get-" + modelData.id
                                primary: !modelData.have && modelData.edition === "standard"
                                text: modelData.have ? (modelData.edition === "dotnet" ? ".NET ✓" : "Installed ✓")
                                    : modelData.busy >= 0 ? Math.round(modelData.busy * 100) + "% · Stop"
                                    : (modelData.edition === "dotnet" ? ".NET" : "Download") + "  " + win.mb(modelData.size)
                                onClicked: if (modelData.busy >= 0) Backend.cancel(modelData.id); else if (!modelData.have) Backend.install(rel.modelData.tag, modelData.edition); else win.page = "installed" } } } } } } }

    // ---------------------------------------------------------------- a project's Open With…
    MouseArea { anchors.fill: parent; z: 40; visible: win.menuFor !== null; onClicked: win.menuFor = null }
    Rectangle { objectName: "openWith"; z: 41; visible: win.menuFor !== null; anchors.centerIn: parent; width: 320; height: owCol.height + 20; radius: 16
        color: Theme.t.menu_bg; border.width: 1; border.color: Theme.t.menu_border
        Column { id: owCol; x: 10; y: 10; width: parent.width - 20; spacing: 2
            Label { leftPadding: 8; bottomPadding: 6; text: win.menuFor ? "Open “" + win.menuFor.name + "” with" : ""; font.weight: Font.DemiBold; elide: Text.ElideRight; width: parent.width }
            Repeater { model: win.menuFor ? Backend.installedList.filter(function (v) { return v.major === win.menuFor.major }) : []
                Pressable { required property var modelData; width: owCol.width; height: 32; radius: 9; color: hovered ? Theme.t.hover : "transparent"
                    onClicked: { var p = win.menuFor.path; win.menuFor = null; Backend.openWith(p, modelData.id) }
                    Label { x: 10; anchors.verticalCenter: parent.verticalCenter; text: "Godot " + modelData.name + (modelData.edition === "dotnet" ? " .NET" : "") } } }
            Rectangle { width: parent.width; height: 1; color: Theme.t.islandLine }
            Pressable { width: owCol.width; height: 32; radius: 9; color: hovered ? Theme.t.hover : "transparent"
                onClicked: { var p = win.menuFor.path; win.menuFor = null; Backend.forgetProject(p) }
                Label { x: 10; anchors.verticalCenter: parent.verticalCenter; text: "Take Off This List"; color: Theme.t.danger } } } }
}
