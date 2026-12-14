import java.io.StringReader;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.zip.ZipFile;
import com.electronwill.nightconfig.toml.TomlParser;
import com.electronwill.nightconfig.core.CommentedConfig;
import net.neoforged.fml.loading.moddiscovery.NightConfigWrapper;

/** Isolated metadata lookup only; no Minecraft or mod classes are loaded. */
public final class ModelGapDependencyProbe {
    private static final String ORIGINAL = "[[dependencies.1.21-1.10]]";
    private static final String CORRECTED = "[[dependencies.modelfix]]";
    private static final int LIMIT = 4 * 1024 * 1024;

    private static String makeControl(String source) {
        int first=source.indexOf(ORIGINAL);
        int second=first<0 ? -1 : source.indexOf(ORIGINAL,first+ORIGINAL.length());
        int third=second<0 ? -1 : source.indexOf(ORIGINAL,second+ORIGINAL.length());
        if (first<0 || second<0 || third>=0) throw new IllegalArgumentException("expected exactly two original headers");
        return source.replace(ORIGINAL,CORRECTED);
    }

    private static void lookup(NightConfigWrapper wrapper,String label,String... path) {
        try { System.out.println(label+" size="+wrapper.getConfigList(path).size()); }
        catch (Exception e) { System.out.println(label+" error="+e.getClass().getName()+":"+e.getMessage()); }
    }

    private static void probe(String label,String text) {
        CommentedConfig config=new TomlParser().parse(new StringReader(text));
        Object root=config.get("dependencies");
        Object mods=config.get("mods");
        if (!(mods instanceof List<?>) || ((List<?>)mods).size()!=1) throw new IllegalStateException("unexpected mods structure");
        Object first=((List<?>)mods).get(0);
        if (!(first instanceof CommentedConfig)) throw new IllegalStateException("unexpected mod entry");
        System.out.println(label+" modId="+((CommentedConfig)first).get("modId"));
        System.out.println(label+" dependencies_root="+(root==null ? "null" : root.getClass().getName()));
        NightConfigWrapper wrapper=new NightConfigWrapper(config);
        lookup(wrapper,label+" lookup_modelfix","dependencies","modelfix");
        lookup(wrapper,label+" lookup_nested_version","dependencies","1","21-1","10");
        lookup(wrapper,label+" lookup_literal_version","dependencies","1.21-1.10");
    }

    public static void main(String[] args) throws Exception {
        if (args.length!=1) throw new IllegalArgumentException("expected one JAR path");
        try (ZipFile zip=new ZipFile(args[0])) {
            var entry=zip.getEntry("META-INF/neoforge.mods.toml");
            if (entry==null || entry.getSize()<0 || entry.getSize()>LIMIT) throw new IllegalArgumentException("metadata missing or oversized");
            byte[] raw;
            try (var stream=zip.getInputStream(entry)) { raw=stream.readNBytes(LIMIT+1); }
            if (raw.length>LIMIT) throw new IllegalArgumentException("metadata oversized");
            String source=new String(raw,StandardCharsets.UTF_8);
            String corrected=makeControl(source);
            probe("actual",source);
            probe("control",corrected);
        }
    }
}
