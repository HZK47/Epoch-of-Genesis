package org.epochsofgenesis.bootstrap;

import net.neoforged.fml.ModContainer;
import net.neoforged.fml.common.Mod;
import net.neoforged.fml.config.ModConfig;
import org.epochsofgenesis.config.CdgServerConfig;

/** Mod entrypoint: registers the server config only; gameplay adapters are added separately. */
@Mod(CdgCore.MOD_ID)
public final class CdgCore {
    public static final String MOD_ID = "cdg_core";
    public static final String RESOURCE_NAMESPACE = "cdg";

    public CdgCore(ModContainer container) {
        container.registerConfig(ModConfig.Type.SERVER, CdgServerConfig.SPEC, "cdg-server.toml");
    }
}
