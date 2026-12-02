#ifndef VISIONDECK_SHARED
#define VISIONDECK_SHARED

texture VDColor : COLOR;
sampler VDSampler { Texture = VDColor; AddressU = CLAMP; AddressV = CLAMP; };
#ifndef VD_PARAM
#define VD_PARAM(name, index) uniform float4 name < source = "visiondeck"; slot = index; >
#endif
VD_PARAM(VDMaster, 0);
VD_PARAM(VDDetail, 1);
VD_PARAM(VDLayout, 2);
static const float3 weights = float3(0.2126, 0.7152, 0.0722);
float luminance(float3 c) { return dot(c, weights); }
float3 withLuminance(float3 chroma, float target) {
    float hi = max(max(chroma.r,chroma.g),chroma.b);
    float lo = min(min(chroma.r,chroma.g),chroma.b);
    float gain = min(1.0,min((1.0-target)/max(hi,0.00001),target/max(-lo,0.00001)));
    return target+chroma*gain;
}
float3 adjust(float3 c, float contrast, float sat, float invert) {
    float y = luminance(c);
    float target = saturate(((invert > 0.5 ? 1.0-y : y)-0.5)*contrast+0.5);
    return withLuminance((c-y)*sat,target);
}
bool inside(float2 uv, float4 r) { return all(uv >= r.xy) && all(uv < r.xy+r.zw); }
void VDVertex(uint id : SV_VertexID, out float4 pos : SV_Position, out float2 uv : TEXCOORD0) {
    uv = float2((id << 1) & 2, id & 2);
    pos = float4(uv*float2(2,-2)+float2(-1,1),0,1);
}

#endif
