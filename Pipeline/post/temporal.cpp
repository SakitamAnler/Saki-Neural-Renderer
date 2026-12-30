// CPU reference pass for two aligned 8-bit video streams.
// Input: horizontal pair (base | candidate), BGRA. Output: one BGRA frame per pair.
// No SDK, model weights, display capture, scene depth, or motion vectors required.
#include <algorithm>
#include <array>
#include <charconv>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <deque>
#include <iostream>
#include <set>
#include <stdexcept>
#include <string>
#include <string_view>
#include <vector>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif
using namespace std;
namespace {
int W, H, N;
const int grid = 8;
float soft(float a, float b, float v) {
    float x = clamp((v - a) / (b - a), 0.f, 1.f);
    return x * x * (3 - 2 * x);
}
struct F2 {
    float x = 0, y = 0;
};
struct C {
    float b = 0, g = 0, r = 0;
    C operator+(C o) const { return {b + o.b, g + o.g, r + o.r}; }
    C operator-(C o) const { return {b - o.b, g - o.g, r - o.r}; }
    C operator*(float a) const { return {b * a, g * a, r * a}; }
    float lum() const { return .0722f * b + .7152f * g + .2126f * r; }
};
F2 operator*(F2 v, float t) { return {v.x * t, v.y * t}; }
F2 operator+(F2 v, F2 u) { return {v.x + u.x, v.y + u.y}; }
template <class T>
T linear(const T *buf, int w, int h, float x, float y) {
    x = clamp(x, 0.f, w - 1.002f);
    y = clamp(y, 0.f, h - 1.002f);
    int ix = int(x), iy = int(y);
    const T *p = buf + ix + iy * w;
    float dx = x - ix, dy = y - iy;
    return (p[0] * (1 - dx) + p[1] * dx) * (1 - dy) + (p[w] * (1 - dx) + p[w + 1] * dx) * dy;
}
struct Surface {
    int w = 0, h = 0;
    vector<float> v;
    void create(int x, int y) {
        w = x;
        h = y;
        v.resize(x * y);
    }
};
struct Frame {
    vector<C> rgb, delta;
    array<Surface, 3> y;
    void load() {
        rgb.resize(N);
        delta.resize(N);
        y[0].create(W, H);
        vector<unsigned char> pair(size_t(N) * 8);
        if (!cin.read(reinterpret_cast<char *>(pair.data()), pair.size()))
            throw runtime_error("Short input pair");
        for (int k = 0; k < N; k++) {
            const auto *a = pair.data() + 4 * (k + (k / W) * W);
            const auto *b = a + 4 * W;
            C p = {float(a[0]), float(a[1]), float(a[2])};
            C q = {float(b[0]), float(b[1]), float(b[2])};
            rgb[k] = p;
            delta[k] = q - p;
            y[0].v[k] = p.lum();
        }
        for (int l = 1; l < 3; l++) {
            const auto &prev = y[l - 1];
            auto &out = y[l];
            out.create(prev.w / 2, prev.h / 2);
            for (int j = 0; j < out.h; j++)
                for (int i = 0; i < out.w; i++) {
                    const float *p = prev.v.data() + 2 * j * prev.w + 2 * i;
                    out.v[j * out.w + i] = (p[0] + p[1] + p[prev.w] + p[prev.w + 1]) * .25f;
                }
        }
    }
};
struct Field {
    int w = (W + grid - 1) / grid, h = (H + grid - 1) / grid;
    vector<F2> flow;
    F2 lookup(float x, float y) const {
        return linear(flow.data(), w, h, (x - 3.5f) / grid, (y - 3.5f) / grid);
    }
    // A three-level SAD search. Keep the displacement small in flat areas,
    // and fit sub-pixel offsets only at the finest level.
    void match(const Frame &a, const Frame &b) {
        flow.resize(w * h);
#pragma omp parallel for schedule(static)
        for (int p = 0; p < w * h; p++) {
            int cx = (p % w) * grid + 4, cy = (p / w) * grid + 4, dx = 0, dy = 0;
            for (int l = 2; l >= 0; l--) {
                auto &src = a.y[l];
                auto &dst = b.y[l];
                int rad = l == 2 ? 4 : 2, st = l == 0 ? 2 : 1;
                int x = clamp(cx >> l, 3 * st, src.w - 1 - 3 * st),
                    y = clamp(cy >> l, 3 * st, src.h - 1 - 3 * st);
                int bx = dx * 2, by = dy * 2;
                float best = 1e15f;
                const float *ref = src.v.data() + x + y * src.w;
                auto score = [&](int u, int v) {
                    if (x + u < 3 * st || x + u >= src.w - 3 * st || y + v < 3 * st ||
                        y + v >= src.h - 3 * st)
                        return 1e15f;
                    float total = (u * u + v * v) * (l == 2 ? 2.2f : .047f);
                    const float *test = dst.v.data() + x + u + (y + v) * src.w;
                    for (int iy = -3; iy <= 3; iy++) {
                        int j = iy * st * src.w;
                        for (int ix = -3; ix <= 3; ix++) {
                            int off = j + ix * st;
                            total += min(abs(ref[off] - test[off]), 35.f);
                        }
                    }
                    return total;
                };
                dx = 0;
                dy = 0;
                best = score(0, 0);
                if (best > 28.f)
                    for (int v = by - rad; v <= by + rad; v++)
                        for (int u = bx - rad; u <= bx + rad; u++) {
                            float val = score(u, v);
                            if (val < best) {
                                dx = u;
                                dy = v;
                                best = val;
                            }
                        }
                if (l == 0) {
                    auto sub = [&](float left, float right) {
                        if (left > 1.e10f || right > 1.e10f)
                            return 0.f;
                        return clamp(.5f * (left - right) / max(2.0f, left + right - 2 * best),
                                     -.5f, .5f);
                    };
                    flow[p] = {dx + sub(score(dx - 1, dy), score(dx + 1, dy)),
                               dy + sub(score(dx, dy - 1), score(dx, dy + 1))};
                }
            }
        }
    }
};
struct Sample {
    Frame f;
    int id;
    Field past, future;
};
float dif(C v) { return .215f * abs(v.b) + .525f * abs(v.g) + .26f * abs(v.r); }
float squared_length(float x, float y) { return x * x + y * y; }
struct TapResult {
    C delta;
    float w;
};
// Accumulate only the estimated correction made by the external pass.
// Confirm the match back to the original source. Reject disocclusions and highlights.
TapResult trace(const deque<Sample> &buffer, int center, int dir, int x, int y, C anchor, C d) {
    float xx = x, yy = y, confidence = 1, total = 0;
    C sum;
    for (int i = 1; i <= 2; i++) {
        int target = center + dir * i;
        if (target < 0 || target >= int(buffer.size()))
            break;
        const Sample &a = buffer[target - dir];
        const Sample &b = buffer[target];
        const Field &outward = dir == 1 ? a.future : a.past;
        const Field &inward = dir == 1 ? b.past : b.future;
        if (outward.flow.empty() || inward.flow.empty())
            break;
        F2 mv = outward.lookup(xx, yy);
        xx += mv.x;
        yy += mv.y;
        if (xx < 0 || yy < 0 || xx >= W - 1 || yy >= H - 1)
            break;
        F2 ret = inward.lookup(xx, yy);
        C src = linear(b.f.rgb.data(), W, H, xx, yy);
        float error = dif(anchor - src);
        float back = squared_length(mv.x + ret.x, mv.y + ret.y);
        float agreement = 1 - soft(2.6f, 16.f, error);
        agreement *= 1 - soft(.6f, 15.f, back) * soft(1.8f, 8.f, error);
        if (agreement < .02f)
            break;
        C r = linear(b.f.delta.data(), W, H, xx, yy);
        confidence *= agreement * (1 - soft(8, 40, dif(d - r)));
        if (confidence < .016f)
            break;
        float weight = (i == 1 ? .84f : .48f) * confidence;
        sum = sum + r * weight;
        total += weight;
    }
    return {sum, total};
}
unsigned char pack(float a) { return static_cast<unsigned char>(clamp(int(a + .5f), 0, 255)); }

int number(string_view ref, int lo, int hi) {
    int out = 0;
    auto end = ref.data() + ref.size();
    auto [ptr, error] = from_chars(ref.data(), end, out);
    if (error != errc() || ptr != end || out < lo || out > hi)
        throw invalid_argument("Integer out of range");
    return out;
}
set<int> boundaries(string_view text, int length) {
    set<int> cuts;
    int prev = 0;
    while (true) {
        auto end = text.find(',');
        int k = number(text.substr(0, end), prev + 1, length);
        if (!prev && k != 1)
            throw invalid_argument("First shot begins at 1");
        cuts.insert(k);
        prev = k;
        if (end == text.npos)
            break;
        text.remove_prefix(end + 1);
    }
    return cuts;
}

void filter(int frames, const set<int> &cuts, float strength, bool temporal) {
    deque<Sample> q;
    vector<unsigned char> bytes(size_t(N) * 4, 255);
    const int radius = temporal ? 2 : 0;
    for (int cursor = 1; cursor <= frames; cursor++) {
        while (!q.empty() && q.front().id < cursor - radius)
            q.pop_front();
        int next = q.empty() ? cursor : q.back().id + 1;
        while (next <= min(frames, cursor + radius)) {
            q.emplace_back();
            Sample &sample = q.back();
            sample.f.load();
            sample.id = next;
            // No field is defined across a cut, so a trace stops on either side.
            if (temporal && !cuts.count(next)) {
                auto &a = q[q.size() - 2];
                a.future.match(a.f, sample.f);
                sample.past.match(sample.f, a.f);
            }
            ++next;
        }
        int center = cursor - q.front().id;
        const Frame &img = q[center].f;
#pragma omp parallel for schedule(static)
        for (int k = 0; k < N; k++) {
            const C rgb = img.rgb[k], d = img.delta[k];
            C change = d;
            if (temporal) {
                int x = k % W, y = k / W;
                auto before = trace(q, center, -1, x, y, rgb, d);
                auto after = trace(q, center, 1, x, y, rgb, d);
                change = (before.delta + after.delta + d) * (1.f / (1.f + before.w + after.w));
            }
            C result = rgb + change * strength;
            bytes[4 * k] = pack(result.b);
            bytes[4 * k + 1] = pack(result.g);
            bytes[4 * k + 2] = pack(result.r);
        }
        if (!cout.write(reinterpret_cast<const char *>(bytes.data()), bytes.size()))
            throw runtime_error("Output write failed");
    }
    if (cin.peek() != char_traits<char>::eof() || cin.bad())
        throw runtime_error("Unexpected input after last pair");
    if (!cout.flush())
        throw runtime_error("Output flush failed");
}
} // namespace

int main(int argc, char **argv) try {
    if (argc == 2 && string_view(argv[1]) == "--version") {
        cout << "saki-temporal-v1\n";
        return 0;
    }
    if (argc != 7)
        throw invalid_argument("saki-temporal width height count cuts amount(1..100) mode(0|1)");
    W = number(argv[1], 64, 4096);
    H = number(argv[2], 64, 4096);
    int frames = number(argv[3], 1, 20000);
    auto cuts = boundaries(argv[4], frames);
    float strength = number(argv[5], 1, 100) / 100.f;
    bool temporal = number(argv[6], 0, 1) == 1;
    N = W * H;
#ifdef _WIN32
    if (_setmode(_fileno(stdin), _O_BINARY) == -1 || _setmode(_fileno(stdout), _O_BINARY) == -1)
        throw runtime_error("Binary pipe unavailable");
#endif
    ios_base::sync_with_stdio(false);
    cin.tie(nullptr);
    filter(frames, cuts, strength, temporal);
    return 0;
} catch (const exception &error) {
    cerr << error.what() << '\n';
    return 1;
}
