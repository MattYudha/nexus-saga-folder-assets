// Nexus/AvatarUnlit — shader preview avatar 3D (Fase 4).
//
// Kenapa shader sendiri, bukan "Unlit/Texture":
//  - Winding .glb terukur CCW-outward (knight_body: 580/582 segitiga setuju
//    dengan NORMAL yang tersimpan, aturan right-hand). glTF right-handed vs
//    Unity left-handed belum dipastikan secara visual, jadi Cull Off membuat
//    preview benar apa pun konvensinya.
//  - Tanpa shader ini tidak ada peneduh murah: .glb ekspor tidak membawa
//    LIGHTMAP/lightmapStatic, jadi half-lambert arah tetap di bawah.
//
// CATATAN BUILD: Shader.Find() hanya aman bila shader ini ikut ter-build.
// Tambahkan ke Graphics settings > Always Included Shaders kalau nanti bikin
// build (di Editor selalu ketemu).
Shader "Nexus/AvatarUnlit"
{
    Properties
    {
        _MainTex ("Texture", 2D) = "white" {}
        _Color ("Tint", Color) = (1,1,1,1)
    }
    SubShader
    {
        Tags { "RenderType" = "Opaque" "Queue" = "Geometry" }
        LOD 100
        Cull Off

        Pass
        {
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "UnityCG.cginc"

            struct appdata
            {
                float4 vertex : POSITION;
                float3 normal : NORMAL;
                float2 uv     : TEXCOORD0;
            };

            struct v2f
            {
                float4 vertex : SV_POSITION;
                float2 uv     : TEXCOORD0;
                float3 nrm    : TEXCOORD1;
            };

            sampler2D _MainTex;
            float4 _MainTex_ST;
            fixed4 _Color;

            v2f vert (appdata v)
            {
                v2f o;
                o.vertex = UnityObjectToClipPos(v.vertex);
                o.uv = TRANSFORM_TEX(v.uv, _MainTex);
                o.nrm = UnityObjectToWorldNormal(v.normal);
                return o;
            }

            fixed4 frag (v2f i) : SV_Target
            {
                // Arah tetap (bukan dari Light) supaya preview tidak bergantung
                // pada light scene; half-lambert -> tetap terbaca 3 dimensi.
                float3 L = normalize(float3(0.35, 0.75, -0.55));
                float lam = saturate(dot(normalize(i.nrm), L) * 0.5 + 0.5);
                return tex2D(_MainTex, i.uv) * _Color * (0.45 + 0.55 * lam);
            }
            ENDCG
        }
    }
}