import QtQuick
import Huginn.Animate

// Animate, "the light table": the stage in the middle like a sheet on a lit table, the tools down the left, and the
// timeline along the bottom, a row of frames for each layer: keyframes as dots (filled when something's drawn on them),
// tweens as tinted runs with an arrow, the red playhead across them all. Enter plays; F5, F6 and F7 make frames,
// keyframes and empty keyframes, as in Adobe's Animate.
GlassWindow {
    id: win
    objectName: "animateWin"
    title: "Animate"; heading: Backend.title; width: 1280; height: 840; minimumWidth: 940; minimumHeight: 620; glow: "top"; padTop: 60; padBottom: 0
    readonly property real cw: 16                       // a frame's width in the timeline
    readonly property real rowH: 30
    readonly property var here: Backend.here
    property var menu: null                             // the timeline's menu: { x, y }
    property string colourFor: ""                       // the colour popup: "fill" | "stroke" | "bg"
    property real textX: 0
    property real textY: 0
    property real textSX: 0
    property real textSY: 0
    property bool typing: false
    readonly property var swatches: ["#1B1F24", "#FFFFFF", "#8A9099", "#E5484D", "#FF8A4C", "#FFC46B", "#7BC67E", "#43D9B8", "#2AABEE", "#2F81F7", "#7B61FF", "#E1306C"]
    Connections { target: Backend; function onSaid(msg, bad) { toast.say(msg, bad) } }
    onClosing: Backend.leaving()
    function exportAs(kind) { Backend.exportTo(kind, Backend.suggestedExport(kind)) }     // (into Videos or Pictures; the notice says where)

    Shortcut { sequence: "Return"; enabled: !win.typing; onActivated: Backend.togglePlay() }
    Shortcut { sequence: "F5"; onActivated: Backend.insertFrame() }
    Shortcut { sequence: "Shift+F5"; onActivated: Backend.removeFrame() }
    Shortcut { sequence: "F6"; onActivated: Backend.insertKeyframe() }
    Shortcut { sequence: "F7"; onActivated: Backend.insertBlankKeyframe() }
    Shortcut { sequence: ","; enabled: !win.typing; onActivated: Backend.goTo(Backend.frame - 1) }
    Shortcut { sequence: "."; enabled: !win.typing; onActivated: Backend.goTo(Backend.frame + 1) }
    Shortcut { sequence: "Home"; enabled: !win.typing; onActivated: Backend.goTo(0) }
    Shortcut { sequence: "End"; enabled: !win.typing; onActivated: Backend.goTo(Backend.length - 1) }
    Shortcut { sequences: [StandardKey.Undo]; enabled: !win.typing; onActivated: Backend.undo() }
    Shortcut { sequences: [StandardKey.Redo, "Ctrl+Shift+Z"]; enabled: !win.typing; onActivated: Backend.redo() }
    Shortcut { sequences: [StandardKey.Save]; onActivated: Backend.save() }
    Shortcut { sequence: "Ctrl+D"; enabled: !win.typing; onActivated: Backend.duplicateChosen() }
    Shortcut { sequences: [StandardKey.SelectAll]; enabled: !win.typing; onActivated: Backend.selectAll() }
    Shortcut { sequence: "Ctrl+N"; onActivated: Backend.newDoc() }
    Shortcut { sequence: "Ctrl+O"; onActivated: Picker.open("Open an animation", [["Animations", "*.hanim"]], function (p) { if (p.length) Backend.open(p[0]) }) }

    // a tool: its picture, and its name and key on hover
    component Tool: Pressable {
        id: tb
        property string tool: ""
        property string icon: ""
        property string tip: ""
        readonly property bool on: Backend.tool === tool
        width: 40; height: 40; radius: 12
        color: on ? Theme.t.accent : hovered ? Theme.t.hover : "transparent"
        onClicked: Backend.setTool(tool)
        Glyph { visible: tb.icon !== ""; anchors.centerIn: parent; name: tb.icon; size: 17; ink: tb.on ? Theme.t.onAccent : Theme.t.icon }
        Rectangle { visible: tb.tool === "rect"; anchors.centerIn: parent; width: 16; height: 12; radius: 2; color: "transparent"; border.width: 2; border.color: tb.on ? Theme.t.onAccent : Theme.t.icon }
        Rectangle { visible: tb.tool === "ellipse"; anchors.centerIn: parent; width: 16; height: 16; radius: 8; color: "transparent"; border.width: 2; border.color: tb.on ? Theme.t.onAccent : Theme.t.icon }
        Rectangle { visible: tb.tool === "line"; anchors.centerIn: parent; width: 20; height: 2; radius: 1; rotation: -40; color: tb.on ? Theme.t.onAccent : Theme.t.icon }
        Rectangle { visible: tb.hovered; z: 9; color: Theme.t.tooltip_bg; border.width: 1; border.color: Theme.t.menu_border; radius: 6
            width: tipL.width + 14; height: 24; anchors { left: parent.right; leftMargin: 10; verticalCenter: parent.verticalCenter }
            Label { id: tipL; anchors.centerIn: parent; font.pixelSize: 11; text: tb.tip + "  " + (Backend.toolKeys[tb.tool] || "") } } }

    islands: [
        // tools, down the left
        Rectangle { objectName: "tools"; x: 12; y: 64; width: toolCol.width + 8; height: toolCol.height + 8; radius: 16
            color: Theme.t.island; border.width: 1; border.color: Theme.t.islandLine
            Column { id: toolCol; x: 4; y: 4; spacing: 2
                Tool { tool: "select"; icon: "select"; tip: "Choose and move" }
                Tool { tool: "brush"; icon: "brush"; tip: "Brush" }
                Tool { tool: "rect"; tip: "Rectangle" }
                Tool { tool: "ellipse"; tip: "Ellipse" }
                Tool { tool: "line"; tip: "Line" }
                Tool { tool: "text"; icon: "type"; tip: "Text" }
                Tool { tool: "eraser"; icon: "eraser"; tip: "Eraser" }
                Rectangle { width: 40; height: 1; color: Theme.t.islandLine }
                // fill and stroke: click to choose; the dot is the stroke's width
                Item { objectName: "fillSwatch"; width: 40; height: 40
                    Rectangle { anchors.centerIn: parent; width: 24; height: 24; radius: 7; color: Backend.fill || "transparent"; border.width: 1; border.color: Theme.t.islandLine
                        Rectangle { visible: Backend.fill === ""; anchors.centerIn: parent; width: 30; height: 2; rotation: -45; color: Theme.t.danger } }
                    MouseArea { anchors.fill: parent; onClicked: win.colourFor = win.colourFor === "fill" ? "" : "fill" } }
                Item { objectName: "strokeSwatch"; width: 40; height: 40
                    Rectangle { anchors.centerIn: parent; width: 30; height: 30; radius: 9; color: "#E9ECF0" }
                    Rectangle { anchors.centerIn: parent; width: 22; height: 22; radius: 11; color: "transparent"; border.width: Math.max(2, Math.min(7, Backend.strokeWidth / 2)); border.color: Backend.stroke || "#B0B6BE" }
                    MouseArea { anchors.fill: parent; onClicked: win.colourFor = win.colourFor === "stroke" ? "" : "stroke" } } } },
        // the show: playing, onion skin, the frame rate; the file
        Island { anchors { right: parent.right; rightMargin: win.liftRight } y: win.topY
            Seg { objectName: "playBtn"; icon: Backend.playing ? "pause" : "play"; tip: (Backend.playing ? "Stop" : "Play") + "  Enter"; onClicked: Backend.togglePlay() }
            Seg { icon: "repeat"; tip: "Loop"; on: Backend.loop; onClicked: Backend.setLoop(!Backend.loop) }
            Seg { objectName: "onionBtn"; icon: "layers"; text: "Onion Skin"; on: Backend.onion; onClicked: Backend.setOnion(!Backend.onion) }
            Seg { text: Backend.fps + " fps"; tip: "Frames each second"; onClicked: { var all = [12, 15, 24, 25, 30, 48, 60]; Backend.setFps(all[(all.indexOf(Backend.fps) + 1) % all.length]) } }
            Seg { icon: "undo"; tip: "Undo  Ctrl+Z"; onClicked: Backend.undo() }
            Seg { icon: "redo"; tip: "Redo  Ctrl+Shift+Z"; onClicked: Backend.redo() }
            Seg { objectName: "exportBtn"; icon: "upload"; text: Backend.exporting >= 0 ? Math.round(Backend.exporting * 100) + "%" : "Export"
                onClicked: win.menu = { x: win.width - 260, y: 56, kind: "export" } }
            Seg { icon: "dots"; tip: "File"; onClicked: win.menu = { x: win.width - 220, y: 56, kind: "file" } } },
        Toast { id: toast; anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 246 } }
    ]

    // ---------------------------------------------------------------- the stage
    AnimStage { id: stage; objectName: "stage"; x: 64; y: 0; width: parent.width - 64; height: timeline.y - 8; backend: Backend
        onTextWanted: function (vx, vy, sx, sy) { win.textX = vx + stage.x; win.textY = vy + stage.y; win.textSX = sx; win.textSY = sy; win.typing = true; words.text = ""; words.focusIn() } }
    TextBox { id: words; objectName: "words"; visible: win.typing; z: 30; x: Math.min(win.textX, parent.width - width - 10); y: win.textY - height / 2; width: 320; height: 34
        placeholder: "Type, then Enter"
        onAccepted: { var t = text; win.typing = false; Backend.addText(win.textSX, win.textSY, t, 72) }
        Keys.onEscapePressed: win.typing = false }

    // ---------------------------------------------------------------- the timeline
    Rectangle { id: timeline; objectName: "timeline"; x: 0; width: parent.width; height: 230; y: parent.height - height; color: Theme.t.island; radius: 0
        border.width: 1; border.color: Theme.t.islandLine
        readonly property real names: 210
        // the layers' names, with show and lock
        Row { x: 10; y: 6; spacing: 4; height: 26
            Seg { icon: "plus"; tip: "New layer"; onClicked: Backend.addLayer() }
            Seg { icon: "copy"; tip: "Duplicate layer"; onClicked: Backend.duplicateLayer() }
            Seg { icon: "trash"; tip: "Delete layer"; onClicked: Backend.deleteLayer() }
            Label { text: "Frame " + (Backend.frame + 1) + " of " + Backend.length; font.pixelSize: 11; secondary: true; anchors.verticalCenter: parent.verticalCenter; leftPadding: 6 } }
        Flickable { id: rows; x: 0; y: 36; width: parent.width; height: parent.height - 36 - 40; contentHeight: Backend.layers.length * win.rowH + 10; clip: true
            boundsBehavior: Flickable.StopAtBounds
            Column { width: parent.width
                Repeater { model: Backend.layers
                    Item { id: lrow; required property var modelData; required property int index; width: rows.width; height: win.rowH
                        Rectangle { anchors.fill: parent; color: lrow.modelData.current ? Qt.alpha(Theme.t.accent, 0.12) : "transparent" }
                        Pressable { objectName: "layer-" + lrow.index; width: timeline.names; height: parent.height; radius: 0; onClicked: Backend.pickLayer(lrow.index)
                            Pressable { x: 6; anchors.verticalCenter: parent.verticalCenter; width: 24; height: 24; radius: 7; onClicked: Backend.setLayer(lrow.index, "visible", !lrow.modelData.visible)
                                Glyph { anchors.centerIn: parent; name: lrow.modelData.visible ? "eye" : "eyeoff"; size: 13 } }
                            Pressable { x: 32; anchors.verticalCenter: parent.verticalCenter; width: 24; height: 24; radius: 7; onClicked: Backend.setLayer(lrow.index, "locked", !lrow.modelData.locked)
                                Glyph { anchors.centerIn: parent; name: lrow.modelData.locked ? "lock" : "unlock"; size: 13; ink: lrow.modelData.locked ? Theme.t.accent : Theme.t.icon } }
                            Label { x: 62; width: parent.width - 70; anchors.verticalCenter: parent.verticalCenter; elide: Text.ElideRight; text: lrow.modelData.name
                                font.weight: lrow.modelData.current ? Font.DemiBold : Font.Normal; font.pixelSize: 12 } }
                        // its frames
                        Item { x: timeline.names; width: rows.width - timeline.names; height: parent.height; clip: true
                            Repeater { model: lrow.modelData.keys
                                Item { required property var modelData
                                    x: modelData.frame * win.cw - frames.contentX; width: (modelData.end - modelData.frame + 1) * win.cw; height: win.rowH
                                    Rectangle { anchors { fill: parent; topMargin: 4; bottomMargin: 4 } radius: 4
                                        color: parent.modelData.tween ? Qt.rgba(0.48, 0.38, 1, 0.28) : (parent.modelData.empty ? "transparent" : Qt.rgba(0.5, 0.55, 0.62, 0.18))
                                        border.width: 1; border.color: Qt.rgba(0.5, 0.55, 0.62, 0.35) }
                                    Rectangle { visible: parent.modelData.tween && parent.width > win.cw * 2; x: win.cw; y: parent.height / 2; width: parent.width - win.cw * 1.6; height: 1.5; color: "#7B61FF" }
                                    Rectangle { x: win.cw / 2 - 4; y: parent.height / 2 - 4; width: 8; height: 8; radius: 4
                                        color: parent.modelData.empty ? "transparent" : Theme.t.text; border.width: 1.5; border.color: Theme.t.text } } }
                            MouseArea { anchors.fill: parent; acceptedButtons: Qt.LeftButton | Qt.RightButton
                                onPressed: function (m) { Backend.pickLayer(lrow.index); Backend.goTo(Math.floor((m.x + frames.contentX) / win.cw))
                                    if (m.button === Qt.RightButton) { var q = mapToItem(win.contentItem, m.x, m.y); win.menu = { x: q.x, y: q.y, kind: "frames" } } }
                                onPositionChanged: function (m) { if (pressed) Backend.goTo(Math.floor((m.x + frames.contentX) / win.cw)) } } } } } } }
        // the frame numbers and the playhead, over the frames (scrolled sideways together)
        Flickable { id: frames; objectName: "frames"; x: timeline.names; y: 8; width: parent.width - timeline.names - 10; height: 22; contentWidth: (Backend.length + 20) * win.cw; clip: true
            boundsBehavior: Flickable.StopAtBounds; flickableDirection: Flickable.HorizontalFlick
            Repeater { model: Math.ceil((Backend.length + 20) / 5)
                Label { required property int index; x: index * 5 * win.cw + 2; y: 3; text: index * 5 + 1; font.pixelSize: 10; secondary: true } }
            Rectangle { x: Backend.length * win.cw; width: 1; height: parent.height; color: Theme.t.islandLine }
            MouseArea { anchors.fill: parent; onPressed: function (m) { Backend.goTo(Math.floor(m.x / win.cw)) } onPositionChanged: function (m) { if (pressed) Backend.goTo(Math.floor(m.x / win.cw)) } } }
        Rectangle { objectName: "playhead"; x: timeline.names + Backend.frame * win.cw - frames.contentX; y: 8; width: win.cw; height: parent.height - 8; color: "transparent"
            visible: x >= timeline.names - 1 && x < timeline.width
            Rectangle { x: parent.width / 2 - 1; y: 14; width: 2; height: parent.height - 14; color: "#E5484D" }
            Rectangle { width: parent.width; height: 14; radius: 3; color: "#E5484D" } }
        // the length, under the layers' names: half a second shorter or longer
        Row { objectName: "lengthRow"; x: 10; anchors { bottom: parent.bottom; bottomMargin: 8 } spacing: 4; height: 26
            Label { text: "Length"; font.pixelSize: 11; secondary: true; anchors.verticalCenter: parent.verticalCenter; rightPadding: 4 }
            Seg { text: "−"; tip: "Half a second shorter"; onClicked: Backend.setLength(Backend.length - Backend.fps / 2) }
            Label { text: (Backend.length / Backend.fps).toFixed(1) + " s"; font.pixelSize: 12; anchors.verticalCenter: parent.verticalCenter; width: 44; horizontalAlignment: Text.AlignHCenter }
            Seg { text: "+"; tip: "Half a second longer"; onClicked: Backend.setLength(Backend.length + Backend.fps / 2) } } }

    // ---------------------------------------------------------------- colours
    Rectangle { objectName: "colours"; visible: win.colourFor !== ""; z: 40; x: 64; y: 330; width: 6 * 34 + 20; height: colCol.height + 20; radius: 14
        color: Theme.t.menu_bg; border.width: 1; border.color: Theme.t.menu_border
        Column { id: colCol; x: 10; y: 10; spacing: 8
            Label { text: win.colourFor === "fill" ? "Fill" : win.colourFor === "stroke" ? "Line" : "Background"; font.weight: Font.DemiBold }
            Grid { columns: 6; spacing: 4
                Repeater { model: win.swatches
                    Rectangle { required property string modelData; width: 30; height: 30; radius: 8; color: modelData; border.width: 1; border.color: Theme.t.islandLine
                        MouseArea { anchors.fill: parent; onClicked: { if (win.colourFor === "bg") Backend.setBackground(parent.modelData); else Backend.setColour(win.colourFor, parent.modelData) } } } } }
            Row { spacing: 6
                Seg { visible: win.colourFor !== "bg"; text: "None"; onClicked: Backend.setColour(win.colourFor, "") }
                TextBox { width: 100; height: 30; placeholder: "#RRGGBB"; onAccepted: { if (win.colourFor === "bg") Backend.setBackground(text); else Backend.setColour(win.colourFor, text) } } }
            Row { visible: win.colourFor === "stroke"; spacing: 4
                Label { text: "Width"; font.pixelSize: 12; anchors.verticalCenter: parent.verticalCenter; rightPadding: 4 }
                Repeater { model: [2, 4, 6, 10, 16, 24]
                    Seg { required property int modelData; text: modelData; on: Math.round(Backend.strokeWidth) === modelData; onClicked: Backend.setStrokeWidth(modelData) } } } } }
    MouseArea { anchors.fill: parent; z: 39; visible: win.colourFor !== ""; onClicked: win.colourFor = "" }

    // ---------------------------------------------------------------- menus: the frames', the file's, export
    MouseArea { anchors.fill: parent; z: 49; visible: win.menu !== null; acceptedButtons: Qt.AllButtons; onClicked: win.menu = null }
    Rectangle { objectName: "menu"; visible: win.menu !== null; z: 50; width: 250; height: menuCol.height + 12; radius: 14; color: Theme.t.menu_bg; border.width: 1; border.color: Theme.t.menu_border
        x: Math.min(win.width - width - 8, win.menu ? win.menu.x : 0); y: Math.max(8, Math.min(win.height - height - 8, win.menu ? win.menu.y - (win.menu.kind === "frames" ? height : 0) : 0))
        Column { id: menuCol; x: 6; y: 6; width: parent.width - 12; spacing: 1
            readonly property string kind: win.menu ? win.menu.kind : ""
            Repeater {
                model: menuCol.kind === "frames" ? [
                        ["Insert Keyframe", "F6", "key"], ["Insert Empty Keyframe", "F7", "blank"], ["Insert Frame", "F5", "frame"], ["Remove Frame", "Shift+F5", "unframe"],
                        win.here.isKey && !win.here.first ? ["Clear Keyframe", "", "clear"] : null, ["-"],
                        win.here.tween ? ["Remove Tween", "", "untween"] : ["Create Motion Tween", "", "tween"],
                        win.here.tween ? ["Ease: none", win.here.ease === "linear" ? "✓" : "", "ease:linear"] : null,
                        win.here.tween ? ["Ease in", win.here.ease === "in" ? "✓" : "", "ease:in"] : null,
                        win.here.tween ? ["Ease out", win.here.ease === "out" ? "✓" : "", "ease:out"] : null,
                        win.here.tween ? ["Ease in and out", win.here.ease === "inout" ? "✓" : "", "ease:inout"] : null].filter(function (x) { return x !== null })
                    : menuCol.kind === "export" ? [["MP4 video", "", "x:mp4"], ["WebM video", "", "x:webm"], ["GIF", "", "x:gif"], ["PNG frames", "", "x:png"]]
                    : menuCol.kind === "file" ? [["New Animation", "Ctrl+N", "new"], ["Open…", "Ctrl+O", "open"], ["Save", "Ctrl+S", "save"], ["-"],
                                                 ["Background Colour…", "", "bg"]] : []
                Item { required property var modelData; width: menuCol.width; height: modelData[0] === "-" ? 9 : 30
                    Rectangle { visible: parent.modelData[0] === "-"; y: 4; width: parent.width; height: 1; color: Theme.t.islandLine }
                    Pressable { visible: parent.modelData[0] !== "-"; objectName: "do-" + (parent.modelData[2] || ""); anchors.fill: parent; radius: 9; color: hovered ? Theme.t.hover : "transparent"
                        onClicked: { var what = parent.modelData[2]; win.menu = null; win.act(what) }
                        Label { x: 10; anchors.verticalCenter: parent.verticalCenter; text: parent.parent.modelData[0]; font.pixelSize: 13 }
                        Label { anchors { right: parent.right; rightMargin: 10; verticalCenter: parent.verticalCenter } text: parent.parent.modelData[1] || ""; font.pixelSize: 11; secondary: true } } } } } }
    function act(what) {
        if (what === "key") Backend.insertKeyframe()
        else if (what === "blank") Backend.insertBlankKeyframe()
        else if (what === "frame") Backend.insertFrame()
        else if (what === "unframe") Backend.removeFrame()
        else if (what === "clear") Backend.clearKeyframe()
        else if (what === "tween") Backend.setTween(true)
        else if (what === "untween") Backend.setTween(false)
        else if (what.indexOf("ease:") === 0) Backend.setEase(what.slice(5))
        else if (what.indexOf("x:") === 0) exportAs(what.slice(2))
        else if (what === "new") Backend.newDoc()
        else if (what === "open") Picker.open("Open an animation", [["Animations", "*.hanim"]], function (p) { if (p.length) Backend.open(p[0]) })
        else if (what === "save") Backend.save()
        else if (what === "bg") colourFor = "bg"
    }
}
