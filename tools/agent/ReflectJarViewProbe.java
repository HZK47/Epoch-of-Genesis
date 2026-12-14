import java.io.File;
import java.util.jar.JarEntry;
import java.util.jar.JarFile;
import java.util.zip.ZipFile;

/** Inspect resource lookup only. This program does not load classes from the inspected JAR. */
public final class ReflectJarViewProbe {
    public static void main(String[] args) throws Exception {
        if (args.length != 1 || Runtime.version().feature() != 21)
            throw new IllegalArgumentException("Expected one JAR and Java 21");
        try (JarFile jar = new JarFile(new File(args[0]), true, ZipFile.OPEN_READ, Runtime.version())) {
            if (!jar.isMultiRelease() || jar.getVersion().feature() != 21)
                throw new IllegalStateException("Expected Java 21 multi-release view");
            String prefix = "net/lenni0451/reflect/bytecode/impl/classfile/";
            String[] names = {"ClassFileBuilder", "ClassFileBuiltClass", "ClassFileClassBuilder", "ClassFileFieldBuilder", "ClassFileMethodBuilder"};
            for (String name : names) {
                String logical = prefix + name + ".class";
                JarEntry resolved = jar.getJarEntry(logical);
                JarEntry explicit = jar.getJarEntry("META-INF/versions/24/" + logical);
                if (resolved != null || explicit == null)
                    throw new IllegalStateException("Unexpected logical or explicit entry: " + name);
            }
            if (jar.getJarEntry("net/lenni0451/reflect/bytecode/impl/asm/ASMBuilder.class") == null)
                throw new IllegalStateException("Root ASM builder is missing");
            System.out.println("runtime_feature=21");
            System.out.println("multi_release=true");
            System.out.println("logical_classfile_entries=0");
            System.out.println("explicit_java24_entries=5");
            System.out.println("root_asm_builder_present=true");
        }
    }
}
