#include "VisionDeck.fxh"
#include "VisionDeck_Regional.fxh"
VD_PARAM(RectA,5); VD_PARAM(EffectA,6);
VD_PARAM(RectB,7); VD_PARAM(EffectB,8);
VD_PARAM(RectC,9); VD_PARAM(EffectC,10);
float3 legacyZones(float3 rgb, float2 uv) {
    // Keep the precedence of existing zone profiles.
    float4 effect;
    if (VDLayout.x>=1 && inside(uv,RectA)) effect=EffectA;
    else if (VDLayout.x>=2 && inside(uv,RectB)) effect=EffectB;
    else if (VDLayout.x>=3 && inside(uv,RectC)) effect=EffectC;
    else return rgb*(1.0-VDDetail.w);
    return adjust(rgb,effect.x,effect.y,effect.z);
}
float4 Zones(float4 pos : SV_Position, float2 uv : TEXCOORD0) : SV_Target {
    float4 c=tex2D(VDSampler,uv);
    if (VDMaster.x<0.5) return c;
    return float4(regionalFilters(legacyZones(c.rgb,uv),uv),c.a);
}
#ifndef VD_COMPOSITOR
technique DynamicZones { pass { VertexShader=VDVertex; PixelShader=Zones; } }
#endif
