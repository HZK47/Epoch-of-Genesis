package cpw.mods.cl;

import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.jar.Attributes;
import java.util.jar.Manifest;

/** Exercises the pinned loader helper on inert manifests; no mod class is loaded. */
public final class ScalaPackageProbe {
    private static final String CLASS_NAME = "com.kotori316.scala_lib.ScalaLanguageProvider";
    private static final String PACKAGE_PATH = "com/kotori316/scala_lib/";

    static final class FixtureLoader extends ClassLoader {
        Package makePackage(String[] a) {
            return definePackage(a[0],a[1],a[2],a[3],a[4],a[5],a[6],null);
        }
    }

    private static Package apply(FixtureLoader loader, Manifest manifest) {
        return ProtectionDomainHelper.tryDefinePackage(
            loader, CLASS_NAME, manifest, manifest::getAttributes, loader::makePackage);
    }

    private static String safe(String value) {
        return value == null ? "<null>" : value;
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) throw new IllegalArgumentException("manifest path required");
        Manifest actual;
        try (InputStream input=Files.newInputStream(Path.of(args[0]))) {
            actual=new Manifest(input);
        }
        Attributes pkg=actual.getAttributes(PACKAGE_PATH);
        String pkgVersion=pkg == null ? null : pkg.getValue(Attributes.Name.IMPLEMENTATION_VERSION);
        System.out.println("actual_main\t"+safe(actual.getMainAttributes().getValue(Attributes.Name.IMPLEMENTATION_VERSION)));
        System.out.println("actual_package_override\t"+safe(pkgVersion));
        FixtureLoader realLoader=new FixtureLoader();
        System.out.println("actual_helper\t"+safe(apply(realLoader,actual).getImplementationVersion()));

        Manifest absent=new Manifest();
        absent.getMainAttributes().put(Attributes.Name.MANIFEST_VERSION,"1.0");
        System.out.println("missing_control\t"+safe(apply(new FixtureLoader(),absent).getImplementationVersion()));

        Manifest override=new Manifest();
        override.getMainAttributes().put(Attributes.Name.MANIFEST_VERSION,"1.0");
        override.getMainAttributes().put(Attributes.Name.IMPLEMENTATION_VERSION,"1.2.3");
        Attributes local=new Attributes();
        local.put(Attributes.Name.IMPLEMENTATION_VERSION,"9.8.7");
        override.getEntries().put(PACKAGE_PATH,local);
        System.out.println("override_control\t"+safe(apply(new FixtureLoader(),override).getImplementationVersion()));
        System.out.println("already_defined_control\t"+safe(apply(realLoader,override).getImplementationVersion()));
    }
}
