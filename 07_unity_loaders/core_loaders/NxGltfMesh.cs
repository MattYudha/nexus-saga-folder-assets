using System;
using System.Collections.Generic;
using System.IO;
using System.Text;
using Newtonsoft.Json.Linq;
using UnityEngine;

namespace Nexus
{
    /// <summary>
    /// Fase 4: pembaca GLB 2.0 minimal untuk preview avatar 3D di panel "DIPAKAI".
    ///
    /// GLB = header 12 byte ("glTF" + versi + panjang), lalu deretan chunk
    /// 8-byte-header (panjang + tipe) + isi: chunk <c>JSON</c> (dokumen glTF)
    /// dan chunk <c>BIN</c> (buffer). Chunk dijajarkan 4 byte, jadi chunk
    /// berikutnya mulai pada start + ((len + 3) &amp; ~3).
    ///
    /// Sumber: <c>rea-work/parsed/3d/export/&lt;stem&gt;.glb</c>, generator
    /// "export_mesh.py (nexus.mesh.v1)". Terverifikasi pada knight_body.glb
    /// (2026-12-22): 1 mesh / 1 primitif TRIANGLES dengan atribut
    /// POSITION, NORMAL, TEXCOORD_0, WEIGHTS_0, JOINTS_0; indeks USHORT;
    /// <c>images</c> = 0 (tekstur TIDAKembedded, jadi diambil dari .mtl).
    /// WEIGHTS_0/JOINTS_0 sengaja TIDAK dipakai — skinning menyusul di Fase 5
    /// lewat slot .skl/.ani di <see cref="NxAvatarPreview"/>.
    ///
    /// Satuan: koordinat korpus dalam CM (knight_body Y 0..135). Skala 0.01 =
    /// konstanta kalibrasi docs/38 (cmToUnit) → tinggi ±1,35 unit.
    /// </summary>
    public static class NxGltfMesh
    {
        /// <summary>Hasil baca: vertex/normal/UV/triangles + informasi material.</summary>
        public sealed class Result
        {
            public Vector3[] Vertices;
            public Vector3[] Normals;
            public Vector2[] Uv;
            public int[] Triangles;
            /// <summary>Batas sebelum disentralkan (sudah dalam unit, bukan cm).</summary>
            public Bounds Bounds;
            public string MaterialName;
            /// <summary>Stem tekstur dari <c>map_Kd</c> pada .mtl sister, atau null.</summary>
            public string TextureStem;
            public string SourcePath;
        }

        /// <summary>
        /// Baca satu GLB. <paramref name="scale"/> dikalikan ke semua vertex
        /// (0.01 untuk cm→unit). <c>error</c> menjelaskan gagal bila null.
        /// Semua primitif TRIANGLES dari semua mesh DIGABUNG jadi satu mesh.
        /// </summary>
        public static Result Load(string glbPath, float scale, out string error)
        {
            error = null;
            if (string.IsNullOrEmpty(glbPath) || !File.Exists(glbPath))
            {
                error = "file tidak ada";
                return null;
            }

            byte[] bytes;
            try { bytes = File.ReadAllBytes(glbPath); }
            catch (Exception ex) { error = ex.Message; return null; }
            if (bytes.Length < 20) { error = "terlalu pendek"; return null; }

            // "glTF" little-endian
            if (bytes[0] != (byte)'g' || bytes[1] != (byte)'l' || bytes[2] != (byte)'T' || bytes[3] != (byte)'F')
            {
                error = "bukan GLB (magic salah)";
                return null;
            }
            int version = BitConverter.ToInt32(bytes, 4);
            if (version != 2) { error = "versi glTF " + version + " (yang didukung: 2)"; return null; }

            byte[] jsonBytes = null, bin = null;
            int off = 12;
            while (off + 8 <= bytes.Length)
            {
                int clen = BitConverter.ToInt32(bytes, off);
                if (clen < 0) break;
                string ctype = Encoding.ASCII.GetString(bytes, off + 4, 4);
                int start = off + 8;
                if (start + clen > bytes.Length) break;
                if (ctype == "JSON") jsonBytes = Sub(bytes, start, clen);
                else if (ctype.StartsWith("BIN", StringComparison.Ordinal)) bin = Sub(bytes, start, clen);
                off = start + ((clen + 3) & ~3);          // chunk 4-byte aligned
            }
            if (jsonBytes == null) { error = "chunk JSON tidak ditemukan"; return null; }
            if (bin == null) bin = new byte[0];

            JObject doc;
            try { doc = JObject.Parse(Encoding.UTF8.GetString(jsonBytes)); }
            catch (Exception ex) { error = "chunk JSON: " + ex.Message; return null; }

            JArray meshes = doc["meshes"] as JArray;
            JArray accs = doc["accessors"] as JArray;
            JArray bvs = doc["bufferViews"] as JArray;
            JArray mats = doc["materials"] as JArray;
            if (meshes == null || accs == null || bvs == null)
            {
                error = "dokumen glTF tanpa meshes/accessors/bufferViews";
                return null;
            }

            var verts = new List<Vector3>();
            var norms = new List<Vector3>();
            var uvs = new List<Vector2>();
            var tris = new List<int>();
            string matName = null;

            // Diagnostik: kenapa nol primitif? Tanpa ini pesan galat hanya
            // "tidak ada primitif TRIANGLES ber-POSITION" dan tidak bisa dilacak.
            int primSeen = 0, primModeSkip = 0, primNoPos = 0, primEmpty = 0;
            var modesSeen = new SortedSet<int>();

            for (int mi = 0; mi < meshes.Count; mi++)
            {
                JArray prims = meshes[mi]["primitives"] as JArray;
                if (prims == null) continue;
                for (int pi = 0; pi < prims.Count; pi++)
                {
                    JObject prim = prims[pi] as JObject;
                    if (prim == null) continue;
                    primSeen++;
                    // glTF 2.0: `mode` yang ABSEN berarti 4 = TRIANGLES (BUKAN 5 —
                    // 5 adalah TRIANGLE_STRIP). Ekspor korpus menulis "mode": 4
                    // secara eksplisit, jadi membandingkan dengan 5 membuat SEMUA
                    // primitif dilewati dan Load() selalu gagal dengan pesan yang
                    // sama menyesatkannya. (OBSERVED 2026-12-22: victory_body.glb,
                    // knight_body.glb, captain_body.glb semuanya mode=4.)
                    int mode = 4;
                    JToken mv = prim["mode"];
                    if (mv != null) { int m2 = SafeInt(mv); if (m2 >= 0) mode = m2; }
                    modesSeen.Add(mode);
                    if (mode != 4 && mode != 5 && mode != 6) { primModeSkip++; continue; }

                    JObject at = prim["attributes"] as JObject;
                    if (at == null || at["POSITION"] == null) { primNoPos++; continue; }

                    Vector3[] v = ReadV3(bytes, bvs, accs, SafeInt(at["POSITION"] as JValue));
                    if (v == null || v.Length == 0) { primEmpty++; continue; }
                    Vector3[] n = at["NORMAL"] != null ? ReadV3(bytes, bvs, accs, SafeInt(at["NORMAL"] as JValue)) : null;
                    Vector2[] t = at["TEXCOORD_0"] != null ? ReadV2(bytes, bvs, accs, SafeInt(at["TEXCOORD_0"] as JValue)) : null;

                    int baseV = verts.Count;
                    for (int k = 0; k < v.Length; k++) verts.Add(v[k] * scale);
                    if (n != null && n.Length == v.Length) for (int k = 0; k < n.Length; k++) norms.Add(n[k]);
                    if (t != null && t.Length == v.Length) for (int k = 0; k < t.Length; k++) uvs.Add(t[k]);

                    JValue iv = prim["indices"] as JValue;
                    if (iv != null)
                    {
                        int[] idx = ReadIndices(bytes, bvs, accs, SafeInt(iv));
                        if (idx != null)
                        {
                            if (mode == 4)
                            {
                                for (int k = 0; k + 2 < idx.Length; k += 3)
                                    AddTri(tris, baseV, verts.Count, idx[k], idx[k + 1], idx[k + 2]);
                            }
                            else if (mode == 5)   // TRIANGLE_STRIP: winding bergantian
                            {
                                for (int k = 0; k + 2 < idx.Length; k++)
                                {
                                    if ((k & 1) == 0) AddTri(tris, baseV, verts.Count, idx[k], idx[k + 1], idx[k + 2]);
                                    else AddTri(tris, baseV, verts.Count, idx[k + 1], idx[k], idx[k + 2]);
                                }
                            }
                            else                  // 6 = TRIANGLE_FAN
                            {
                                for (int k = 2; k < idx.Length; k++)
                                    AddTri(tris, baseV, verts.Count, idx[0], idx[k], idx[k - 1]);
                            }
                        }
                    }
                    else
                    {
                        for (int k = 0; k + 2 < v.Length; k += 3)
                            AddTri(tris, baseV, verts.Count, k, k + 2, k + 1);
                    }

                    if (matName == null && mats != null && prim["material"] != null)
                    {
                        int mIdx = SafeInt(prim["material"] as JValue);
                        if (mIdx >= 0 && mIdx < mats.Count)
                        {
                            JObject mo = mats[mIdx] as JObject;
                            if (mo != null) matName = mo["name"] != null ? mo["name"].Value<string>() : null;
                        }
                    }
                }
            }

            if (verts.Count == 0)
            {
                // Directory.Build props / rsp file ini TIDAK meng-impor System.Linq,
                // jadi SortedSet<int>.ToArray() tidak ada. Bangun string-nya manual.
                var sb = new StringBuilder();
                foreach (int m in modesSeen)
                {
                    if (sb.Length > 0) sb.Append(",");
                    sb.Append(m);
                }
                error = string.Format(
                    "tidak ada primitif TRIANGLES ber-POSITION (mesh={0} primitif dilihat={1} " +
                    "mode di luar 4/5/6={2} tanpa POSITION={3} POSITION kosong={4} mode terlihat=[{5}])",
                    meshes.Count, primSeen, primModeSkip, primNoPos, primEmpty, sb.ToString());
                return null;
            }
            if (tris.Count == 0) error = "primitif tanpa indeks & kurang dari 3 vertex";

            var res = new Result
            {
                Vertices = verts.ToArray(),
                Normals = norms.Count == verts.Count ? norms.ToArray() : null,
                Uv = uvs.Count == verts.Count ? uvs.ToArray() : null,
                Triangles = tris.ToArray(),
                MaterialName = matName,
                TextureStem = ReadMtlTexture(glbPath),
                SourcePath = glbPath,
            };
            res.Bounds = BoundsOf(res.Vertices);
            return res;
        }

        /// <summary>Bangun <see cref="Mesh"/> Unity dari hasil <see cref="Load"/>.</summary>
        public static Mesh BuildMesh(Result r, string name)
        {
            var m = new Mesh { name = name };
            m.vertices = r.Vertices;
            m.triangles = r.Triangles;
            if (r.Normals != null) m.normals = r.Normals;
            if (r.Uv != null) m.uv = r.Uv;
            m.RecalculateBounds();
            return m;
        }

        // ------------------------------------------------------------------ internal

        private static Bounds BoundsOf(Vector3[] v)
        {
            if (v == null || v.Length == 0) return new Bounds(Vector3.zero, Vector3.one);
            Vector3 min = v[0], max = v[0];
            for (int i = 1; i < v.Length; i++)
            {
                if (v[i].x < min.x) min.x = v[i].x;
                if (v[i].y < min.y) min.y = v[i].y;
                if (v[i].z < min.z) min.z = v[i].z;
                if (v[i].x > max.x) max.x = v[i].x;
                if (v[i].y > max.y) max.y = v[i].y;
                if (v[i].z > max.z) max.z = v[i].z;
            }
            Vector3 c = (min + max) * 0.5f;
            return new Bounds(c, max - min);
        }

        private static byte[] Sub(byte[] src, int start, int len)
        {
            var d = new byte[len];
            Array.Copy(src, start, d, 0, len);
            return d;
        }

        /// <summary>
        /// Satu segitiga ke daftar triangle Unity. glTF memakai CCW sebagai sisi
        /// depan sementara Unity memakai CW, jadi urutannya dibalik di sini —
        /// satu-satunya tempat pembalikan itu terjadi (dulu tersebar di tiga
        /// cabang mode dan mudah selisih).
        /// </summary>
        private static void AddTri(List<int> tris, int baseV, int max, int a, int b, int c)
        {
            int ia = a + baseV, ib = b + baseV, ic = c + baseV;
            if (ia >= max || ib >= max || ic >= max) return;
            tris.Add(ia); tris.Add(ic); tris.Add(ib);
        }

        /// <summary>
        /// Angka glTF → int. Parameter <see cref="JToken"/> bukan <see cref="JValue"/>:
        /// indexer JObject/JArray selalu mengembalikan JToken, jadi JValue akan
        /// memicu CS1503 di tiap pemanggilan.
        /// </summary>
        private static int SafeInt(JToken v)
        {
            if (v == null || v.Type == JTokenType.Null) return -1;
            int i;
            // JValue.Integer/Long juga ter-parse sebagai string → satu jalur cukup.
            if (int.TryParse(v.Value<string>(), out i)) return i;
            try { return v.Value<int>(); }
            catch { return -1; }
        }

        private static int CompCount(string type)
        {
            switch (type)
            {
                case "SCALAR": return 1;
                case "VEC2": return 2;
                case "VEC3": return 3;
                case "VEC4": return 4;
                case "MAT2": return 4;
                case "MAT3": return 9;
                case "MAT4": return 16;
            }
            return 1;
        }

        private static int ElementSize(int componentType)
        {
            switch (componentType)
            {
                case 5120: return 1;   // BYTE
                case 5121: return 1;   // UNSIGNED_BYTE
                case 5122: return 2;   // SHORT
                case 5123: return 2;   // UNSIGNED_SHORT
                case 5124: return 4;   // INT
                case 5125: return 4;   // UNSIGNED_INT
                case 5126: return 4;   // FLOAT
            }
            return 4;
        }

        /// <summary>
        /// Baca satu accessor sebagai float[]. GLB little-endian; BitConverter
        /// ikut host (x86/x64/ARM little-endian) — sama, jadi aman.
        /// </summary>
        private static float[] ReadFlat(byte[] bin, JArray bvs, JArray accs, int accIdx)
        {
            if (accIdx < 0 || accIdx >= accs.Count) return null;
            JObject a = accs[accIdx] as JObject;
            if (a == null) return null;

            int bvIdx = a["bufferView"] != null ? SafeInt(a["bufferView"]) : -1;
            JObject bv = (bvIdx >= 0 && bvIdx < bvs.Count) ? bvs[bvIdx] as JObject : null;

            int bufOff = (bv != null && bv["byteOffset"] != null) ? SafeInt(bv["byteOffset"]) : 0;
            int accOff = a["byteOffset"] != null ? SafeInt(a["byteOffset"]) : 0;
            int ct = a["componentType"] != null ? SafeInt(a["componentType"]) : 5126;
            string type = a["type"] != null ? (a["type"].Value<string>() ?? "SCALAR") : "SCALAR";
            int count = a["count"] != null ? SafeInt(a["count"]) : 0;
            int es = ElementSize(ct);
            // byteStride absen = tightly packed (stride = ukuran satu elemen).
            int stride = (bv != null && bv["byteStride"] != null) ? SafeInt(bv["byteStride"]) : es;
            if (stride <= 0) stride = es;

            int n = count * CompCount(type);
            var outv = new float[n];
            int p0 = bufOff + accOff;
            for (int i = 0; i < n; i++)
            {
                int p = p0 + i * stride;
                if (p + es > bin.Length) break;
                switch (ct)
                {
                    case 5126: outv[i] = BitConverter.ToSingle(bin, p); break;
                    case 5125: outv[i] = BitConverter.ToUInt32(bin, p); break;
                    case 5124: outv[i] = BitConverter.ToInt32(bin, p); break;
                    case 5123: outv[i] = BitConverter.ToUInt16(bin, p); break;
                    case 5122: outv[i] = BitConverter.ToInt16(bin, p); break;
                    case 5121: outv[i] = bin[p]; break;
                    case 5120: outv[i] = (sbyte)bin[p]; break;
                }
            }
            return outv;
        }

        private static Vector3[] ReadV3(byte[] bin, JArray bvs, JArray accs, int accIdx)
        {
            float[] f = ReadFlat(bin, bvs, accs, accIdx);
            if (f == null) return null;
            int n = f.Length / 3;
            var v = new Vector3[n];
            for (int i = 0; i < n; i++) v[i] = new Vector3(f[i * 3], f[i * 3 + 1], f[i * 3 + 2]);
            return v;
        }

        private static Vector2[] ReadV2(byte[] bin, JArray bvs, JArray accs, int accIdx)
        {
            float[] f = ReadFlat(bin, bvs, accs, accIdx);
            if (f == null) return null;
            int n = f.Length / 2;
            var v = new Vector2[n];
            for (int i = 0; i < n; i++) v[i] = new Vector2(f[i * 2], f[i * 2 + 1]);
            return v;
        }

        private static int[] ReadIndices(byte[] bin, JArray bvs, JArray accs, int accIdx)
        {
            float[] f = ReadFlat(bin, bvs, accs, accIdx);
            if (f == null) return null;
            var t = new int[f.Length];
            for (int i = 0; i < f.Length; i++) t[i] = (int)f[i];
            return t;
        }

        /// <summary>
        /// Stem tekstur dari <c>map_Kd</c> di file .mtl sister (glTF ekspor ini
        /// tidak membawa <c>images</c>). Contoh: knight_body.mtl → "knight_body".
        /// </summary>
        private static string ReadMtlTexture(string glbPath)
        {
            string p = Path.ChangeExtension(glbPath, ".mtl");
            if (string.IsNullOrEmpty(p) || !File.Exists(p)) return null;
            try
            {
                string[] lines = File.ReadAllLines(p);
                for (int i = 0; i < lines.Length; i++)
                {
                    string line = lines[i];
                    if (line == null || !line.StartsWith("map_Kd", StringComparison.OrdinalIgnoreCase)) continue;
                    string tok = line.Substring(6).Trim();
                    if (tok.Length == 0) continue;
                    // opsi OpenGL (-s opts, -o opts) bisa mendahului nama file.
                    int sp = tok.LastIndexOf(' ');
                    if (sp >= 0) tok = tok.Substring(sp + 1);
                    tok = tok.Replace('\\', '/').Trim();
                    int slash = tok.LastIndexOf('/');
                    if (slash >= 0) tok = tok.Substring(slash + 1);
                    string stem = Path.GetFileNameWithoutExtension(tok);
                    if (!string.IsNullOrEmpty(stem)) return stem;
                }
            }
            catch { /* .mtl tidak terbaca → biarkan null */ }
            return null;
        }
    }
}