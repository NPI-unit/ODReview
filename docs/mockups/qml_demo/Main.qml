import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ApplicationWindow {
    id: win
    width: 1360; height: 820
    visible: true
    title: "ODReview QML demo"
    property bool dark: startTheme === "dark"
    property int tool: 0
    property real threshold: 0.20

    // colour tokens from nkreview/theme (style.py), light and dark
    QtObject {
        id: t
        property color bg: dark ? "#1B2330" : "#FAFBFC"
        property color panel: dark ? "#1F2837" : "#FFFFFF"
        property color bar: dark ? "#181F2B" : "#F2F4F7"
        property color fg: dark ? "#E8ECF2" : "#1A2233"
        property color fg2: dark ? "#98A2B3" : "#5A6577"
        property color muted: dark ? "#969DAA" : "#616B7C"
        property color border: dark ? "#364152" : "#E3E7EE"
        property color accent: dark ? "#5B9CFF" : "#2161D9"
        property color accentSoft: dark ? "#25344B" : "#E9EFFB"
        property color onAccent: dark ? "#1B2330" : "#FFFFFF"
        property color warn: dark ? "#F5A742" : "#975E0C"
        property color ok: dark ? "#4CC596" : "#1B7A4D"
        property color hover: dark ? "#293241" : "#F3F3F5"
        Behavior on bg { ColorAnimation { duration: 260 } }
        Behavior on panel { ColorAnimation { duration: 260 } }
        Behavior on bar { ColorAnimation { duration: 260 } }
        Behavior on fg { ColorAnimation { duration: 260 } }
        Behavior on fg2 { ColorAnimation { duration: 260 } }
        Behavior on border { ColorAnimation { duration: 260 } }
        Behavior on accentSoft { ColorAnimation { duration: 260 } }
    }

    palette.window: t.bg
    palette.base: t.panel
    palette.text: t.fg
    palette.windowText: t.fg
    palette.buttonText: t.fg
    palette.button: t.panel
    palette.highlight: t.accent
    palette.highlightedText: t.onAccent
    palette.mid: t.border
    palette.dark: t.muted
    palette.light: t.panel
    color: t.bg

    ListModel {
        id: images
        ListElement { name: "FE01R3_001"; st: "done"; tag: "26 open" }
        ListElement { name: "FE01R3_002"; st: "run"; tag: "" }
        ListElement { name: "FE01R3_003"; st: "done"; tag: "" }
        ListElement { name: "Control positive 2_026"; st: "wait"; tag: "19 open" }
        ListElement { name: "1g6j-1_028"; st: "wait"; tag: "⟲" }
        ListElement { name: "v7e5-2_029"; st: "done"; tag: "" }
        ListElement { name: "FE02R3-20x_010"; st: "done"; tag: "" }
        ListElement { name: "FE02R3-20x_011"; st: "wait"; tag: "" }
    }
    ListModel { id: nuclei }
    property var hist: [4, 8, 14, 22, 34, 48, 60, 70, 74, 68, 58, 46, 36, 30, 26, 24, 20, 16, 12, 9, 6, 4, 3, 2]
    property int confirmed: 0

    Component.onCompleted: {
        let s = 7
        const rnd = () => { s = (s * 16807) % 2147483647; return s / 2147483647 }
        for (let i = 0; i < 38; i++)
            nuclei.append({ x: rnd(), y: rnd(), r: 18 + rnd() * 12, pale: rnd() < 0.25, done: false })
    }

    // ------------------------------------------------------------ pieces

    component Section: ColumnLayout {
        id: sec
        property string title
        property bool open: true
        default property alias content: inner.data
        spacing: 0
        Layout.fillWidth: true
        Rectangle {
            Layout.fillWidth: true
            implicitHeight: 36
            color: hm.containsMouse ? t.hover : "transparent"
            RowLayout {
                anchors.fill: parent; anchors.leftMargin: 12; spacing: 6
                Text {
                    text: "›"; color: t.fg2; font.pixelSize: 16
                    rotation: sec.open ? 90 : 0
                    Behavior on rotation { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
                }
                Text { text: sec.title; color: t.fg; font.pixelSize: 12; font.weight: Font.DemiBold; Layout.fillWidth: true }
            }
            MouseArea { id: hm; anchors.fill: parent; hoverEnabled: true; onClicked: sec.open = !sec.open; cursorShape: Qt.PointingHandCursor }
        }
        Item {
            Layout.fillWidth: true
            implicitHeight: sec.open ? inner.implicitHeight + 12 : 0
            clip: true
            Behavior on implicitHeight { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
            ColumnLayout { id: inner; x: 14; width: parent.width - 28; spacing: 8; opacity: sec.open ? 1 : 0
                Behavior on opacity { NumberAnimation { duration: 180 } } }
        }
        Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: t.border }
    }

    component Small: Text { color: t.fg2; font.pixelSize: 11 }

    // ------------------------------------------------------------ toolbar

    header: ToolBar {
        implicitHeight: 56
        background: Rectangle { color: t.bar
            Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: t.border } }
        RowLayout {
            anchors.fill: parent; anchors.leftMargin: 14; anchors.rightMargin: 14; spacing: 12
            ColumnLayout { spacing: 0
                Text { text: "Ref sandbox"; color: t.fg; font.pixelSize: 13; font.weight: Font.DemiBold }
                Small { text: "FE01R3_002, round 1 of 3" } }
            Rectangle {
                Layout.leftMargin: 18
                radius: 8; color: t.border
                implicitWidth: segRow.width + 4; implicitHeight: 32
                Rectangle {
                    radius: 6; color: t.panel; y: 2; height: 28
                    property Item cur: segRep.count, segRep.itemAt(win.tool)
                    x: cur ? cur.x + 2 : 2
                    width: cur ? cur.width : 0
                    Behavior on x { NumberAnimation { duration: 200; easing.type: Easing.OutCubic } }
                    Behavior on width { NumberAnimation { duration: 200; easing.type: Easing.OutCubic } }
                }
                Row { id: segRow; x: 2; y: 2
                    Repeater { id: segRep; model: ["Select", "Draw", "I₀ field"]
                        delegate: Item { width: lbl.implicitWidth + 26; height: 28
                            Text { id: lbl; anchors.centerIn: parent; text: modelData; font.pixelSize: 12
                                color: index === win.tool ? t.fg : t.fg2
                                font.weight: index === win.tool ? Font.DemiBold : Font.Normal }
                            MouseArea { anchors.fill: parent; onClicked: win.tool = index; cursorShape: Qt.PointingHandCursor } } } }
            }
            Item { Layout.fillWidth: true }
            Small { text: "Controls" }
            ComboBox {
                id: styleBox
                model: ["Basic", "Material", "FluentWinUI3", "Fusion", "macOS"]
                currentIndex: Math.max(0, model.indexOf(startStyle))
                onActivated: bridge.restart(currentText, win.dark ? "dark" : "light")
                implicitWidth: 150
            }
            Small { text: "Dark" }
            Switch { checked: win.dark
                // Basic and Fusion follow the palette live; the others pick light or dark at start
                onToggled: ["Basic", "Fusion"].includes(startStyle) ? win.dark = checked
                                                                  : bridge.restart(startStyle, checked ? "dark" : "light") }
            Button {
                text: "Search or run a command      ⌘K"
                flat: true
                onClicked: pal.open()
                implicitWidth: 260
            }
            Button {
                id: confirmBtn
                text: "Confirm image"
                highlighted: true
                contentItem: Text { text: confirmBtn.text; color: t.onAccent; font.pixelSize: 12; font.weight: Font.DemiBold
                    horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                background: Rectangle { radius: 8; implicitHeight: 32; implicitWidth: 130
                    color: confirmBtn.down ? Qt.darker(t.accent, 1.15) : confirmBtn.hovered ? Qt.lighter(t.accent, 1.08) : t.accent
                    Behavior on color { ColorAnimation { duration: 120 } } }
                onClicked: { for (let i = 0; i < nuclei.count; i++) nuclei.setProperty(i, "done", true); win.confirmed = nuclei.count }
            }
        }
    }

    // ------------------------------------------------------------ body

    SplitView {
        anchors.fill: parent
        handle: Rectangle { implicitWidth: 1; color: SplitHandle.hovered ? t.accent : t.border }

        Rectangle {
            SplitView.preferredWidth: 250; SplitView.minimumWidth: 180
            color: t.bar
            ColumnLayout {
                anchors.fill: parent; anchors.margins: 8; spacing: 4
                Text { text: "IMAGES"; color: t.muted; font.pixelSize: 11; font.weight: Font.DemiBold; leftPadding: 8; topPadding: 4 }
                ListView {
                    id: list
                    Layout.fillWidth: true; Layout.fillHeight: true
                    model: images; currentIndex: 1; spacing: 2; clip: true
                    highlight: Rectangle { radius: 6; color: t.accentSoft }
                    highlightMoveDuration: 160
                    delegate: Item {
                        id: del
                        width: ListView.view.width; height: 30
                        Rectangle { anchors.fill: parent; radius: 6; color: ma.containsMouse && !del.ListView.isCurrentItem ? t.hover : "transparent" }
                        RowLayout {
                            anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 10; spacing: 8
                            Rectangle { width: 8; height: 8; radius: 4
                                color: model.st === "done" ? t.ok : model.st === "run" ? t.accent : "transparent"
                                border.color: t.muted; border.width: model.st === "wait" ? 1.5 : 0 }
                            Text { text: model.name; Layout.fillWidth: true; elide: Text.ElideRight; font.pixelSize: 13
                                color: del.ListView.isCurrentItem ? t.accent : t.fg
                                font.weight: del.ListView.isCurrentItem ? Font.DemiBold : Font.Normal }
                            Text { text: model.tag; color: t.warn; font.pixelSize: 11 }
                        }
                        MouseArea { id: ma; anchors.fill: parent; hoverEnabled: true; onClicked: list.currentIndex = index }
                    }
                }
            }
        }

        ColumnLayout {
            SplitView.fillWidth: true
            spacing: 0
            TabBar {
                id: tabs
                Layout.fillWidth: true
                background: Rectangle { color: t.bar; Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: t.border } }
                Repeater { model: ["Image", "Pipeline", "Cells table"]
                    TabButton { text: modelData; width: implicitWidth + 20 } }
            }
            StackLayout {
                currentIndex: tabs.currentIndex
                Layout.fillWidth: true; Layout.fillHeight: true

                Rectangle {
                    color: "#ECE5DC"; clip: true
                    Item {
                        id: stage
                        width: parent.width; height: parent.height
                        Repeater {
                            model: nuclei
                            delegate: Item {
                                x: model.x * stage.width - width / 2; y: model.y * stage.height - height / 2
                                width: model.r * 2 + 10; height: model.r * 2 + 10
                                scale: nm.containsMouse ? 1.08 : 1
                                Behavior on scale { NumberAnimation { duration: 120 } }
                                Rectangle { anchors.centerIn: parent; width: model.r * 2; height: model.r * 2; radius: width / 2
                                    color: model.pale ? "#BFA08C" : "#7A5442" }
                                Rectangle { anchors.fill: parent; radius: width / 2; color: "transparent"; border.width: 2
                                    border.color: model.done ? t.ok : model.pale ? t.warn : t.accent
                                    Behavior on border.color { ColorAnimation { duration: 200 } } }
                                MouseArea { id: nm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                    onClicked: { nuclei.setProperty(index, "done", !model.done); win.confirmed += model.done ? 1 : -1 } }
                            }
                        }
                        DragHandler { target: stage }
                        WheelHandler {
                            target: stage; property: "scale"
                            acceptedModifiers: Qt.NoModifier
                        }
                        PinchHandler { target: stage }
                    }
                    Rectangle {
                        anchors.right: parent.right; anchors.bottom: parent.bottom; anchors.margins: 12
                        radius: 8; color: t.panel; opacity: 0.92; implicitWidth: hint.implicitWidth + 20; implicitHeight: 28
                        Small { id: hint; anchors.centerIn: parent; text: "Click a nucleus to confirm it. Drag to pan, scroll or pinch to zoom." }
                    }
                }
                Rectangle { color: t.panel
                    Text { anchors.centerIn: parent; text: "Pipeline editor"; color: t.fg2 } }
                Rectangle { color: t.panel
                    Text { anchors.centerIn: parent; text: "Cells table"; color: t.fg2 } }
            }
        }

        Rectangle {
            SplitView.preferredWidth: 320; SplitView.minimumWidth: 260
            color: t.panel
            ColumnLayout {
                anchors.left: parent.left; anchors.right: parent.right
                spacing: 0
                Rectangle { Layout.fillWidth: true; implicitHeight: 36; color: t.bar
                    Text { anchors.verticalCenter: parent.verticalCenter; x: 14; text: "Inspector"; color: t.fg; font.pixelSize: 12; font.weight: Font.DemiBold }
                    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: t.border } }

                Section {
                    title: "Nucleus size"
                    RangeSlider { id: size; Layout.fillWidth: true; from: 1; to: 25; first.value: 4; second.value: 14.5; stepSize: 0.5 }
                    RowLayout { Layout.fillWidth: true
                        Small { text: "min " + size.first.value.toFixed(1) + " µm" }
                        Item { Layout.fillWidth: true }
                        Small { text: "max " + size.second.value.toFixed(1) + " µm" } }
                }
                Section {
                    title: "OD of confirmed nuclei"
                    Item {
                        Layout.fillWidth: true; implicitHeight: 90
                        Row {
                            anchors.bottom: parent.bottom; spacing: 2
                            Repeater { model: win.hist
                                Rectangle {
                                    width: (parent.parent.width - 2 * (win.hist.length - 1)) / win.hist.length
                                    height: modelData / 74 * 86; anchors.bottom: parent.bottom; radius: 2
                                    property bool pos: (index + 0.5) / win.hist.length * 0.6 >= win.threshold
                                    color: pos ? t.warn : t.accent; opacity: 0.8
                                    Behavior on color { ColorAnimation { duration: 150 } } } }
                        }
                        Rectangle { x: win.threshold / 0.6 * parent.width; width: 2; height: parent.height; color: t.warn }
                    }
                    Slider { Layout.fillWidth: true; from: 0; to: 0.6; value: win.threshold; onMoved: win.threshold = value }
                    RowLayout { Layout.fillWidth: true
                        Small { text: "0.0" }
                        Item { Layout.fillWidth: true }
                        Small { text: "threshold " + win.threshold.toFixed(2); color: t.warn }
                        Item { Layout.fillWidth: true }
                        Small { text: "0.6" } }
                }
                Section {
                    title: "Classes"; open: false
                    ComboBox { Layout.fillWidth: true; model: ["pos / neg", "Ki67 0 to 3+"] }
                }
                Section {
                    title: "I₀ fields"; open: false
                    Small { text: "Ring per cell, inner 2 µm, outer 6 µm" }
                }
            }
        }
    }

    // ------------------------------------------------------------ status bar

    footer: Rectangle {
        implicitHeight: 28; color: t.bar
        Rectangle { width: parent.width; height: 1; color: t.border }
        RowLayout {
            anchors.fill: parent; anchors.leftMargin: 14; anchors.rightMargin: 14; spacing: 18
            Small { text: nuclei.count + " nuclei, " + win.confirmed + " confirmed" }
            Small { text: (nuclei.count - win.confirmed) + " open" }
            ProgressBar { implicitWidth: 140; value: nuclei.count ? win.confirmed / nuclei.count : 0
                Behavior on value { NumberAnimation { duration: 300; easing.type: Easing.OutCubic } } }
            Item { Layout.fillWidth: true }
            Small { text: "Zoom " + Math.round(stage.scale * 100) + " %" }
        }
    }

    // ------------------------------------------------------------ ⌘K palette

    Shortcut { sequence: "Ctrl+K"; onActivated: pal.open() }

    Popup {
        id: pal
        x: (win.width - width) / 2; y: 70
        width: 480; padding: 6; modal: true; focus: true
        property var cmds: ["Export study as package", "Export cells to Excel", "Open study…", "Toggle sidebar", "Contrast view", "Confirm image", "Next image"]
        onOpened: { field.text = ""; field.forceActiveFocus() }
        background: Rectangle { radius: 12; color: t.panel; border.color: t.border }
        enter: Transition { ParallelAnimation {
            NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 140 }
            NumberAnimation { property: "scale"; from: 0.96; to: 1; duration: 160; easing.type: Easing.OutCubic } } }
        exit: Transition { NumberAnimation { property: "opacity"; to: 0; duration: 100 } }
        ColumnLayout {
            width: parent.width; spacing: 4
            TextField { id: field; Layout.fillWidth: true; placeholderText: "Search or run a command"
                onAccepted: pal.close() }
            Repeater {
                model: pal.cmds.filter(c => c.toLowerCase().includes(field.text.toLowerCase()))
                Rectangle { Layout.fillWidth: true; implicitHeight: 32; radius: 7
                    color: index === 0 ? t.accentSoft : cm.containsMouse ? t.hover : "transparent"
                    Text { anchors.verticalCenter: parent.verticalCenter; x: 10; text: modelData; color: t.fg; font.pixelSize: 13 }
                    MouseArea { id: cm; anchors.fill: parent; hoverEnabled: true; onClicked: pal.close() } }
            }
        }
    }
}
