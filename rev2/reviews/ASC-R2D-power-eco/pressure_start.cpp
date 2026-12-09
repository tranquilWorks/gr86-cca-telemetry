// Run the shipping pressure computation against controlled ramps and restarts.
// The fixture synthesizes ADC inputs for a 75 psi ratiometric sensor.
#include "../../../firmware/rev1/cca_telemetry/src/oil_model.h"
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>

int main(int argc, char **argv) {
    if (argc != 4) return 2;
    const double slope = std::atof(argv[1]), initial = std::atof(argv[2]), final = std::atof(argv[3]);
    if (!(slope > 0 && initial >= 0 && final >= 4.90 && final <= 5.10)) return 2;
    oil::Calibration cal;
    for (auto *channel : {&cal.signal, &cal.excitation}) {
        channel->points = 3;
        channel->raw[0] = 0;
        channel->raw[1] = 2.5f;
        channel->volts[0] = 0;
        channel->volts[1] = 5;
        channel->maxError = .005f;
    }
    int first = -1, bad = 0, recovered = 0;
    auto read = [&](double rail) {
        return oil::evaluate(float(rail*.25), float(rail*.5), cal);
    };
    int end = int(std::ceil(std::max(0.,final-initial) / slope * 1000)) + 2;
    for (int i = 0; i <= end; ++i) {
        double rail = std::min(final, initial + slope*i/1000.);
        auto sample = read(rail);
        if (!sample.flags) {
            if (first < 0) first = i;
            if (rail < 4.75 + oil::kRemoteExcitationDrop + .005 - .00001 ||
                std::fabs(sample.psi - 75.) > .001) ++bad;
        } else if (std::isfinite(sample.psi)) {
            ++bad;
        }
    }
    for (double fault : {0., 2.5, 4.5, 5.35}) {
        auto sample = read(fault);
        if (!sample.flags || std::isfinite(sample.psi)) ++bad;
        auto restored = read(final);
        recovered += !restored.flags && std::fabs(restored.psi-75.) <= .001;
    }
    std::printf("%d %d %d\n",first,bad,recovered);
    return first >= 0 && !bad && recovered == 4 ? 0 : 1;
}
