// Independent red/black finite-volume solve of odd mode in modes.cpp geometry.
// Distances in mm. Opposing trace replaced by a zero-potential symmetry plane.
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cuda_runtime.h>
#include <iomanip>
#include <iostream>
#include <stdexcept>
#include <vector>
using namespace std;
void ck(cudaError_t s) {
    if (s != cudaSuccess)
        throw runtime_error(cudaGetErrorString(s));
}
struct Case {
    int id, inner, res;
    double w, g, h, t, er, side, opposite;
};
struct Rect {
    int offset, stride, nx, ny;
    double omega;
};
struct Node {
    double a, b, c, d;
};
struct Coeff {
    vector<Node> k;
    vector<double> init;
    vector<Rect> grids;
    vector<signed char> bc;
};
vector<double> axis(initializer_list<double> edges, double step) {
    vector<double> a(1, 0.);
    for (auto z : edges) {
        double start = a.back();
        if (z - start <= 1e-9)
            continue;
        int n = (int)ceil((z - start) / step);
        for (int i = 1; i <= n; i++)
            a.push_back(start + (z - start) * i / n);
    }
    return a;
}
void build(Coeff &a, const Case &s, bool air) {
    double l = s.g * .5, r = l + s.w, h = s.h, b = h + s.t, dx = .02 / s.res;
    auto x = axis({l, r, r + s.side, 1.8}, dx);
    auto y = axis({h, b, b + .01, b + s.opposite}, dx);
    int nx = x.size(), ny = y.size(), stride = 32 * ((nx + 33) / 32),
        offset = (int)a.k.size() + stride + 1;
    a.grids.push_back({offset, stride, nx, ny, 2. / (1. + 3.8 / max(nx, ny))});
    int size = (ny + 2) * stride + (int)a.k.size();
    a.k.resize(size);
    a.init.resize(size);
    a.bc.resize(size);
    for (int j = 0; j < ny; j++)
        for (int i = 0; i < nx; i++) {
            int p = offset + j * stride + i;
            double W = i ? x[i] - x[i - 1] : 0, E = i + 1 < nx ? x[i + 1] - x[i] : 0;
            double S = j ? y[j] - y[j - 1] : 0, N = j + 1 < ny ? y[j + 1] - y[j] : 0;
            auto eps = [&](double v) {
                return air ? 1. : (v < h ? s.er : s.inner ? 4.4 : v < b + .01 ? 3.5 : 1.);
            };
            double hi = eps(y[j] + N / 2), lo = eps(y[j] - S / 2);
            double ew = (S * lo + N * hi) * .5, ns = (E + W) * .5;
            a.k[p] = {W ? ew / W : 0, E ? ew / E : 0, S ? ns * lo / S : 0, N ? ns * hi / N : 0};
            bool z = y[j] >= h - 1e-8 && y[j] <= b + 1e-8;
            if (z && x[i] >= l - 1e-8 && x[i] <= r + 1e-8) {
                a.bc[p] = 1;
                a.init[p] = 1;
            } else if (j == 0 || i == 0 || (s.inner && s.opposite < 1 && j + 1 == ny) ||
                       (z && s.side < 1 && x[i] >= r + s.side - 1e-8))
                a.bc[p] = -1;
        }
}
__global__ void sweep(const Rect *g, const Node *c, const signed char *bc, double *u, int color) {
    Rect r = g[blockIdx.z];
    int y = blockIdx.y * blockDim.y + threadIdx.y;
    int x = (blockIdx.x * blockDim.x + threadIdx.x) * 2 + ((y + color) & 1);
    if (y >= r.ny || x >= r.nx)
        return;
    int s = r.stride, p = r.offset + y * s + x;
    if (bc[p])
        return;
    auto k = c[p];
    double f = (k.a * u[p - 1] + k.b * u[p + 1] + k.c * u[p - s] + k.d * u[p + s]) /
               (k.a + k.b + k.c + k.d);
    u[p] += r.omega * (f - u[p]);
}
template <typename T> T *copyto(const vector<T> &v) {
    T *p = nullptr;
    ck(cudaMalloc(&p, sizeof(T) * v.size()));
    ck(cudaMemcpy(p, v.data(), v.size() * sizeof(T), cudaMemcpyHostToDevice));
    return p;
}
void run(vector<Case> &cases) {
    Coeff a;
    int nx = 0, ny = 0;
    for (auto &s : cases)
        for (bool air : {false, true}) {
            build(a, s, air);
            nx = max(nx, a.grids.back().nx);
            ny = max(ny, a.grids.back().ny);
        }
    auto g = copyto(a.grids);
    auto k = copyto(a.k);
    auto u = copyto(a.init);
    auto bc = copyto(a.bc);
    vector<double> charge(a.grids.size()), err(charge), balance(charge);
    auto v = a.init;
    dim3 block(32, 4), grid((nx + 63) / 64, (ny + 3) / 4, a.grids.size());
    int its = 0;
    for (;;) {
        if (its > 15000)
            throw runtime_error("convergence");
        int count = its == 0 ? max(nx, ny) * 3 : 300;
        for (int i = 0; i < count; i++)
            for (int color : {0, 1})
                sweep<<<grid, block>>>(g, k, bc, u, color);
        its += count;
        ck(cudaGetLastError());
        ck(cudaMemcpy(v.data(), u, v.size() * sizeof(double), cudaMemcpyDeviceToHost));
        for (size_t n = 0; n < a.grids.size(); n++) {
            auto r = a.grids[n];
            int w = r.stride;
            double q = 0, f = 0, e = 0;
            for (int j = 0; j < r.ny; j++)
                for (int i = 0; i < r.nx; i++) {
                    int p = r.offset + j * w + i;
                    auto c = a.k[p];
                    double U = v[p], den = c.a + c.b + c.c + c.d;
                    double residual = c.a * (U - v[p - 1]) + c.b * (U - v[p + 1]) +
                                      c.c * (U - v[p - w]) + c.d * (U - v[p + w]);
                    if (!isfinite(residual))
                        throw runtime_error("nonfinite");
                    if (a.bc[p]) {
                        if (a.bc[p] > 0)
                            q += residual;
                        f += residual;
                    } else
                        e = max(e, abs(residual / den));
                }
            if (!(q > 0))
                throw runtime_error("charge");
            charge[n] = q * 8.8541878128;
            balance[n] = abs(f / q);
            err[n] = e;
        }
        if (*max_element(err.begin(), err.end()) < 1e-10 &&
            *max_element(balance.begin(), balance.end()) < 2e-6)
            break;
    }
    ck(cudaFree(g));
    ck(cudaFree(k));
    ck(cudaFree(u));
    ck(cudaFree(bc));
    for (size_t n = 0; n < cases.size(); n++) {
        double z = 2e12 / (299792458. * sqrt(charge[2 * n] * charge[2 * n + 1]));
        cout << setprecision(12) << cases[n].id << ',' << z << ','
             << max(err[2 * n], err[2 * n + 1]) << ',' << max(balance[2 * n], balance[2 * n + 1])
             << ',' << its << '\n';
    }
    cout.flush();
    cases.clear();
}
int main() {
    Case c;
    vector<Case> v;
    cout << "id,Zdiff,residual,relative_net_charge,sweeps\n";
    while (cin >> c.id >> c.inner >> c.res >> c.w >> c.g >> c.h >> c.t >> c.er >> c.side >>
           c.opposite) {
        if (!(c.res >= 1 && c.res <= 5 && c.w > 0 && c.w < .5 && c.g > 0 && c.g < .5 && c.t > .01 &&
              c.t < .12 && c.h > .05 && c.h < .6 && c.er > 2 && c.er < 7 && c.opposite > 0 &&
              c.opposite < 2 && c.side > 0 && c.side <= 1))
            throw runtime_error("input");
        v.push_back(c);
        if (v.size() == 32)
            run(v);
    }
    if (!cin.eof())
        throw runtime_error("incomplete input");
    if (!v.empty())
        run(v);
}
