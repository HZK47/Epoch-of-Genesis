import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.zip.*;
import org.spongepowered.include.com.google.gson.Gson;
public final class WorldHostMixinProbe {
    static final class Config { List<String> client; }
    public static void main(String[] args) throws Exception {
        try (ZipFile zip = new ZipFile(args[0])) {
            ZipEntry entry = zip.getEntry("world-host.mixins.json");
            try (Reader reader = new InputStreamReader(zip.getInputStream(entry), StandardCharsets.UTF_8)) {
                Config config = new Gson().fromJson(reader, Config.class);
                long nulls = config.client.stream().filter(Objects::isNull).count();
                System.out.println("client_entries=" + config.client.size());
                System.out.println("client_null_entries=" + nulls);
                System.out.println("last_entry_null=" + (config.client.get(config.client.size() - 1) == null));
            }
        }
    }
}
