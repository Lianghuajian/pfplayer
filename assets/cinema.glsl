//!HOOK MAIN
//!BIND HOOKED
//!DESC PF cinema - contrast adaptive detail
vec4 hook() {
    vec4 src = HOOKED_tex(HOOKED_pos);
    vec3 Y = vec3(0.2126, 0.7152, 0.0722);
    float c=dot(src.rgb,Y);
    vec4 n=vec4(dot(HOOKED_texOff(vec2(-1,0)).rgb,Y),
                dot(HOOKED_texOff(vec2(1,0)).rgb,Y),
                dot(HOOKED_texOff(vec2(0,-1)).rgb,Y),
                dot(HOOKED_texOff(vec2(0,1)).rgb,Y));
    float lo=min(min(n.x,n.y),min(n.z,n.w));
    float hi=max(max(n.x,n.y),max(n.z,n.w));
    float spread=hi-lo;
    float gain=0.45*smoothstep(0.012,0.07,spread)*(1.0-smoothstep(0.18,0.5,spread));
    float detail=clamp((c-dot(n,vec4(0.25)))*gain,-0.022,0.022);
    float bounded=clamp(c+detail,min(c,lo),max(c,hi));
    src.rgb += vec3((bounded-c)*smoothstep(0.025,0.12,c)*(1.0-smoothstep(0.84,1.0,c)));
    return src;
}
