// Write and read back the paired curve groups produced by groom.py.
// Use a little-endian host. Positions and per-point diameters are in
// centimetres.
#ifdef __MINGW32__
#include <pthread.h>
#endif
#include <Alembic/AbcCoreOgawa/All.h>
#include <Alembic/AbcGeom/All.h>
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>
using namespace Alembic::Abc;
using namespace Alembic::AbcGeom;
namespace Og = Alembic::AbcCoreOgawa;
void require(bool a, std::string what = "stream failure") {
  if (!a)
    throw std::runtime_error(what);
}
using std::vector;
template <class T> vector<T> readVec(std::ifstream &in, size_t n) {
  vector<T> data(n);
  in.read(reinterpret_cast<char *>(data.data()), sizeof(T) * n);
  require(bool(in));
  return data;
}
void meta(OCompoundProperty &p, const char *s, const vector<int32_t> &x) {
  OInt32GeomParam a(p, s, false, kUniformScope, 1);
  a.set(OInt32GeomParam::Sample(Int32ArraySample(x), kUniformScope));
}
void make(const char *input, const char *output) {
  static_assert(sizeof(V3f) == 12 && sizeof(C3f) == 12 && sizeof(V2f) == 8);
  std::ifstream in(input, std::ios::binary);
  require(in.is_open(), "no payload");
  auto header = readVec<int32_t>(in, 2);
  require(header[0] == 20261229 && header[1] > 0 && header[1] <= 16 &&
              header[1] % 2 == 0,
          "bad header");
  require(!std::filesystem::exists(output), "refusing to overwrite");
  OArchive arc(Og::WriteArchive(), output, ErrorHandler::kThrowPolicy);
  OObject parent(arc, kTop);
  OXform xf(parent, "Saki");
  auto attrs = xf.getSchema().getArbGeomParams();
  OInt16Property(attrs, "groom_version_major").set(1);
  OInt16Property(attrs, "groom_version_minor").set(5);
  OStringProperty(attrs, "groom_tool").set("Saki mesh flow 1.0");
  int32_t serial = 0;
  for (int i = 0; i < header[1]; ++i) {
    auto h = readVec<int32_t>(in, 4);
    int g = h[0], guide = h[1], n = h[2], l = h[3];
    require(g == i / 2 && guide == i % 2 && n > 0 && n <= 200000 && l > 2 &&
                l <= 255 && n * l <= 10000000,
            "bad group header");
    const int64_t block = int64_t(n) * (int64_t(l) * 28 + 8);
    require(int64_t(std::filesystem::file_size(input)) - int64_t(in.tellg()) >=
                block,
            "short payload");
    auto P = readVec<V3f>(in, n * l);
    auto W = readVec<float>(in, n * l);
    auto UV = readVec<V2f>(in, n);
    auto Color = readVec<C3f>(in, n * l);
    const auto finite3 = [](const auto &a) {
      return std::isfinite(a[0]) && std::isfinite(a[1]) && std::isfinite(a[2]);
    };
    require(std::all_of(P.begin(), P.end(), finite3) &&
                std::all_of(Color.begin(), Color.end(), finite3),
            "invalid position or color");
    for (const auto &v : UV)
      require(std::isfinite(v[0]) && std::isfinite(v[1]), "invalid root UV");
    for (float w : W)
      require(std::isfinite(w) && w > 0.f, "invalid strand diameter");
    std::string label =
        ("Group_" + std::to_string(g)) + (guide ? "_guides" : "_hair");
    OCurves curves(xf, label);
    auto &s = curves.getSchema();
    vector<int32_t> sizes(n, l), ids(n), groups(n, g), guides(n, guide);
    for (int k = 0; k < n; ++k)
      ids[k] = serial++;
    OFloatGeomParam::Sample widths(FloatArraySample(W), kVertexScope);
    OCurvesSchema::Sample sample(P3fArraySample(P), Int32ArraySample(sizes),
                                 kLinear, kNonPeriodic, widths);
    s.set(sample);
    auto p = s.getArbGeomParams();
    meta(p, "groom_group_id", groups);
    meta(p, "groom_guide", guides);
    meta(p, "groom_id", ids);
    OV2fGeomParam uv(p, "groom_root_uv", false, kUniformScope, 1);
    uv.set(OV2fGeomParam::Sample(V2fArraySample(UV), kUniformScope));
    OC3fGeomParam col(p, "groom_color", false, kVertexScope, 1);
    col.set(OC3fGeomParam::Sample(C3fArraySample(Color), kVertexScope));
    std::vector<float> rough(n, .48f);
    OFloatGeomParam roughParam(p, "groom_roughness", false, kUniformScope, 1);
    roughParam.set(
        OFloatGeomParam::Sample(FloatArraySample(rough), kUniformScope));
  }
  require(in.peek() == EOF, "unexpected tail");
}
int inspect(const char *file) {
  IArchive arc(Og::ReadArchive(), file, ErrorHandler::kThrowPolicy);
  IObject root(arc.getTop(), "Saki");
  int totals[2] = {0};
  int verts = 0;
  require(root.getNumChildren() > 0 && root.getNumChildren() % 2 == 0,
          "empty or unpaired groom");
  for (size_t i = 0; i < root.getNumChildren(); ++i) {
    const auto id = root.getChildHeader(i).getName();
    ICurves crv(root, id);
    auto &s = crv.getSchema();
    auto sample = s.getValue();
    auto ap = s.getArbGeomParams();
    auto guides =
        IInt32GeomParam(ap, "groom_guide").getExpandedValue().getVals();
    auto group =
        IInt32GeomParam(ap, "groom_group_id").getExpandedValue().getVals();
    auto uv = IV2fGeomParam(ap, "groom_root_uv").getExpandedValue().getVals();
    auto col = IC3fGeomParam(ap, "groom_color").getExpandedValue().getVals();
    auto w = s.getWidthsParam().getExpandedValue().getVals();
    size_t n = sample.getCurvesNumVertices()->size(),
           v = sample.getPositions()->size();
    require(n > 0 && guides->size() == n && group->size() == n &&
            uv->size() == n);
    require(w->size() == v && col->size() == v && v >= n * 3 &&
            sample.getType() == kLinear);
    for (size_t j = 0; j < n; ++j)
      require((*guides)[j] == int(i % 2) && (*group)[j] == int(i / 2),
              "wrong curve metadata");
    for (size_t j = 0; j < v; ++j)
      require(std::isfinite((*w)[j]) && (*w)[j] > 0.f, "bad width");
    totals[(*guides)[0]] += int(n);
    verts += int(v);
    std::cout << id << " group=" << (*group)[0] << " guide=" << (*guides)[0]
              << " curves=" << n << " points=" << v << " width=" << (*w)[0]
              << " color=" << (*col)[0] << "\n";
  }
  std::cout << "OK render=" << totals[0] << " guides=" << totals[1]
            << " points=" << verts << "\n";
  return 0;
}
int main(int argc, char **argv) {
  try {
    if (argc == 3)
      make(argv[1], argv[2]);
    if (argc == 3 || argc == 2)
      return inspect(argv[argc - 1]);
    std::cerr << "usage: saki-abc [payload] output.abc\n";
    return 2;
  } catch (const std::exception &e) {
    std::cerr << "Groom: " << e.what() << '\n';
    return 1;
  }
}
