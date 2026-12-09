// Replay a permitted calibration against the exact shipped pressure calculation.
#include "oil_model.h"
#include <cmath>
#include <cstdio>
#include <initializer_list>

int main() {
    oil::Calibration calibration;
    constexpr double channelResidualV = 0.014;
    for (auto* channel : {&calibration.signal, &calibration.excitation}) {
        channel->points = 3;
        channel->raw[0] = 0;
        channel->raw[1] = 2.5;
        channel->volts[0] = 0;
        channel->volts[1] = 5;
        channel->maxError = channelResidualV;
    }

    constexpr double actualPsi = 150.0;
    constexpr double sensorErrorPsi = -1.5;
    constexpr double referenceUncertaintyPsi = 0.2;
    constexpr double sharedCurrentA = 0.075;
    constexpr double boardConnectorV = 4.90;
    constexpr double hotLoopOhm = 0.24;
    // J704 forward path and return used by the submitted harness model.
    const double groundDropV = sharedCurrentA * 0.0013371994809905463;
    const double sensedExcitationV = boardConnectorV + groundDropV + sharedCurrentA * 0.134575;
    const double remoteExcitationV = boardConnectorV - sharedCurrentA * hotLoopOhm;
    const double signalV = groundDropV + remoteExcitationV * (0.1 + 0.8 * (actualPsi + sensorErrorPsi) / 150.0);
    const auto result = oil::evaluate((signalV - channelResidualV) * 0.5,
                                      (sensedExcitationV + channelResidualV) * 0.5, calibration);
    const double guardedErrorPsi = std::abs(result.psi - actualPsi) + referenceUncertaintyPsi;
    std::printf("Actual: %.2f psi, reported: %.5f psi, flags: %u, guarded error: %.5f psi\n",
                actualPsi, result.psi, static_cast<unsigned>(result.flags), guardedErrorPsi);
    return (result.flags == 0 && guardedErrorPsi > 3.0) ? 0 : 1;
}
