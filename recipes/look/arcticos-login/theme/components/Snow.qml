// Light snowfall: a dozen small soft white dots drifting down at a slant.
// Kept cheap on purpose: about 12 particles on screen, one small texture,
// no affectors.
import QtQuick
import QtQuick.Particles

Item {
    id: snow
    property Ui ui
    property bool running: true
    readonly property real s: ui ? ui.s : 1
    visible: running

    ParticleSystem {
        id: sys
        running: snow.running
    }

    ImageParticle {
        system: sys
        source: "../flake.svg"
        color: "#FFFFFF"
        alpha: 0.95
        alphaVariation: 0.05
    }

    Emitter {
        system: sys
        // a strip just above the top edge, wider than the screen on the left
        // because the flakes drift to the right
        x: -60 * snow.s
        y: -12 * snow.s
        width: snow.width + 60 * snow.s
        height: 1
        // about 12 flakes on a 1440-wide screen, more on wider ones
        emitRate: 0.9 * snow.width / (1440 * snow.s)
        lifeSpan: 15000
        // as if it had been snowing for a while already
        startTime: 15000
        size: 11 * snow.s
        sizeVariation: 4 * snow.s
        velocity: PointDirection {
            x: 3.5 * snow.s
            xVariation: 1.5 * snow.s
            y: 72 * snow.s
            yVariation: 20 * snow.s
        }
    }
}
