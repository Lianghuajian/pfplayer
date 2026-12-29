//!HOOK MAIN
//!BIND HOOKED
//!DESC PF portrait - edge-aware luma smoothing
vec4 hook() {
    vec4 src = HOOKED_tex(HOOKED_pos);
    vec3 Y = vec3(0.2126, 0.7152, 0.0722);
    float c = dot(src.rgb, Y);
    vec4 n = vec4(dot(HOOKED_texOff(vec2(-1,0)).rgb,Y),
                  dot(HOOKED_texOff(vec2(1,0)).rgb,Y),
                  dot(HOOKED_texOff(vec2(0,-1)).rgb,Y),
                  dot(HOOKED_texOff(vec2(0,1)).rgb,Y));
    vec4 d = n - c;
    vec4 w = exp2(-d*d*1250.0);
    float noise = dot(w,d) / (1.0 + dot(w,vec4(1.0)));
    float edges = smoothstep(0.001,0.016,dot(d,d));
    float detail = clamp(c-dot(n,vec4(0.25)),-0.045,0.045);
    float correction = mix(0.44*noise,0.17*detail,edges);
    src.rgb += vec3(correction * smoothstep(0.01,0.10,c) * (1.0-smoothstep(0.85,1.0,c)));
    return src;
}
