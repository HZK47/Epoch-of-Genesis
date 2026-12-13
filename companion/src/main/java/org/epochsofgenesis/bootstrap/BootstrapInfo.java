package org.epochsofgenesis.bootstrap;

/** Build-only infrastructure marker; no gameplay implementation. */
public final class BootstrapInfo {
    private BootstrapInfo() {}
    public static String namespace() { return "cdg"; }
}
