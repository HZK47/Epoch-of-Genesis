import java.io.*;
import java.nio.file.*;
import java.util.*;
import java.util.function.*;
import net.neoforged.jarjar.selection.JarSelector;

public final class TwoParentJarSelectorProbe {
    static final String META = "META-INF/jarjar/metadata.json";
    static final Map<String,String> NAMES = Map.of(
       "META-INF/jarjar/Registrate-MC1.21-1.3.0+67.jar", "library:registrate",
       "META-INF/jarjar/flywheel-neoforge-1.21.1-1.0.6.jar", "flywheel",
       "META-INF/jarjar/ponder-neoforge-1.0.82+mc1.21.1.jar", "ponder",
       "META-INF/jarjar/productivelib-1.21.1-0.2.0.jar", "productivelib",
       "META-INF/jarjar/flywheel-neoforge-1.21.1-1.0.4-30.jar", "flywheel",
       "META-INF/jarjar/ponder-neoforge-1.0.81+mc1.21.1.jar", "ponder");
    static String norm(Path p) { return p.toString().replace('\\','/'); }
    static String identify(String s) { int i=s.indexOf('|'); return i<0 ? s : NAMES.getOrDefault(s.substring(i+1),"unknown:"+s); }
    public static void main(String[] args) throws Exception {
       if (args.length != 3 || !(args[2].equals("forward") || args[2].equals("reverse")))
          throw new IllegalArgumentException("two metadata paths and order required");
       Map<String,byte[]> roots=Map.of("create",Files.readAllBytes(Path.of(args[0])),"productivemetalworks",Files.readAllBytes(Path.of(args[1])));
       BiFunction<String,Path,Optional<InputStream>> reader=(s,p)-> roots.containsKey(s) && norm(p).equals(META)
          ? Optional.of(new ByteArrayInputStream(roots.get(s))) : Optional.empty();
       BiFunction<String,Path,Optional<String>> child=(s,p)-> roots.containsKey(s) && NAMES.containsKey(norm(p))
          ? Optional.of(s+"|"+norm(p)) : Optional.empty();
       List<String> input=args[2].equals("forward") ? List.of("create","productivemetalworks") : List.of("productivemetalworks","create");
       List<String> selected=JarSelector.detectAndSelect(input,reader,child,TwoParentJarSelectorProbe::identify,
           failures -> new IllegalStateException("selector failures: "+failures));
       Collections.sort(selected);
       for (String v:selected) System.out.println(identify(v)+"\t"+v);
    }
}
