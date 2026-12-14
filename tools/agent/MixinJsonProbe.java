import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import org.spongepowered.include.com.google.gson.Gson;
import org.spongepowered.include.com.google.gson.annotations.SerializedName;

/** Parse one already-bounded JSON input with the pinned Mixin library's shaded Gson. */
public final class MixinJsonProbe {
    static final class Config {
        @SerializedName("package") String pkg;
        Boolean required;
        String plugin;
        Integer maxShiftBy;
        List<String> mixins;
        List<String> client;
        List<String> server;
    }
    static final class Result {
        String status;
        String exception;
        Config config;
    }
    public static void main(String[] args) throws IOException {
        Result result = new Result();
        try (Reader reader = new InputStreamReader(System.in, StandardCharsets.UTF_8)) {
            result.config = new Gson().fromJson(reader, Config.class);
            result.status = result.config == null ? "null_config" : "parsed";
        } catch (RuntimeException ex) {
            result.status = "parse_error";
            result.exception = ex.getClass().getName();
        }
        StringBuilder output = new StringBuilder();
        new Gson().toJson(result, output);
        System.out.println(output);
    }
}
