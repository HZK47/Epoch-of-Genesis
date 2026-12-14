import com.google.gson.*;
import com.mojang.serialization.JsonOps;
import net.minecraft.tags.TagFile;
import net.minecraft.util.GsonHelper;
import java.io.*;
import java.nio.charset.StandardCharsets;

/** Small isolated reader/codec probe. No mod classes are loaded. */
public class DataJsonCodecProbe {
  private static void amounts(JsonElement el, JsonArray output) {
    if (el.isJsonObject()) {
      for (var entry : el.getAsJsonObject().entrySet()) {
        if (entry.getKey().equals("amount") && entry.getValue().isJsonPrimitive()
            && entry.getValue().getAsJsonPrimitive().isNumber()) output.add(entry.getValue().getAsNumber());
        else amounts(entry.getValue(), output);
      }
    } else if (el.isJsonArray()) for (JsonElement child : el.getAsJsonArray()) amounts(child, output);
  }
  public static void main(String[] args) throws Exception {
    if (args.length != 1 || !(args[0].equals("tag") || args[0].equals("recipe")))
      throw new IllegalArgumentException("expected tag or recipe");
    String content = new String(System.in.readAllBytes(), StandardCharsets.UTF_8);
    JsonObject out = new JsonObject();
    try {
      JsonElement parsed = args[0].equals("tag")
          ? JsonParser.parseReader(new StringReader(content))
          : GsonHelper.fromJson(new Gson(), new StringReader(content), JsonElement.class);
      out.addProperty("json", parsed.isJsonNull() ? "null" : parsed.isJsonObject() ? "object" : "other");
      if (args[0].equals("tag")) {
        var result = TagFile.CODEC.parse(JsonOps.INSTANCE, parsed);
        if (result.result().isPresent()) {
          TagFile tag = result.result().get();
          out.addProperty("codec", "accepted");
          out.addProperty("values", tag.entries().size());
          out.addProperty("remove", tag.remove().size());
        } else {
          out.addProperty("codec", "rejected");
          out.addProperty("error", result.error().map(e -> e.message()).orElse("unknown"));
        }
      } else if (parsed.isJsonObject()) {
        JsonObject obj = parsed.getAsJsonObject();
        out.addProperty("has_experience", obj.has("experience"));
        out.addProperty("has_cookingtime", obj.has("cookingtime"));
        out.addProperty("has_type", obj.has("type"));
        out.addProperty("has_result", obj.has("result"));
        if (obj.has("type") && obj.get("type").isJsonPrimitive())
          out.addProperty("recipe_type", obj.get("type").getAsString());
        if (obj.has("tool")) {
          JsonElement tool = obj.get("tool");
          out.addProperty("tool_kind", tool.isJsonArray() ? "array" : tool.isJsonObject() ? "object" : "other");
          if (tool.isJsonArray()) out.addProperty("tool_count", tool.getAsJsonArray().size());
        }
        JsonArray values = new JsonArray();
        amounts(obj, values);
        out.add("numeric_amounts", values);
      }
    } catch (Throwable ex) {
      out.addProperty("failure_class", ex.getClass().getName());
      out.addProperty("failure_message", String.valueOf(ex.getMessage()));
    }
    System.out.println(out);
  }
}
