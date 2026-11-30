import org.apache.calcite.jdbc.CalciteSchema;
import org.apache.calcite.sql.SqlNode;
import org.apache.calcite.tools.Planner;
import sqlsolver.api.entry.Verification;
import sqlsolver.sql.calcite.CalciteSupport;
import sqlsolver.sql.preprocess.rewrite.SqlNodePreprocess;
import sqlsolver.sql.schema.Schema;
import sqlsolver.superopt.logic.VerificationResult;

import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.Arrays;

import static sqlsolver.sql.SqlSupport.parsePreprocess;

public class SqlSolverDriver {
  private static String oneLine(String s) {
    return s.replace("\r", " ").replace("\n", " ").trim().replaceAll(";\\s*$", "");
  }

  private static String clip(Throwable e) {
    String m = e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage());
    m = m.replace("\n", " ").replace("\r", " ");
    return m.length() > 220 ? m.substring(0, 220) : m;
  }

  private static String diag(String sql, CalciteSchema schemaPlus) {
    String pre;
    try {
      pre = parsePreprocess(sql, CalciteSupport.getPlanner(schemaPlus));
    } catch (Throwable e) {
      return "PREPROCESS_FAIL " + clip(e);
    }
    final Planner planner = CalciteSupport.getPlanner(schemaPlus);
    SqlNode parsed;
    try {
      parsed = planner.parse(pre);
    } catch (Throwable e) {
      return "PARSE_FAIL " + clip(e);
    }
    SqlNode validated;
    try {
      validated = planner.validate(parsed);
    } catch (Throwable e) {
      return "VALIDATE_FAIL " + clip(e);
    }
    try {
      planner.rel(validated);
    } catch (Throwable e) {
      return "PLAN_FAIL " + clip(e);
    }
    return "OK";
  }

  public static void main(String[] args) throws Exception {
    final String sql0 = oneLine(Files.readString(Paths.get(args[0])));
    final String sql1 = oneLine(Files.readString(Paths.get(args[1])));
    final String schemaString = Files.readString(Paths.get(args[2]));

    try {
      final Schema schema = CalciteSupport.getSchema(schemaString);
      final CalciteSchema schemaPlus = CalciteSupport.getCalciteSchema(schema);
      SqlNodePreprocess.setSchema(schema);
      CalciteSupport.USER_DEFINED_FUNCTIONS.clear();
      CalciteSupport.addUserDefinedFunctions(Arrays.asList(sql0, sql1));
      System.out.println("DIAG q1 " + diag(sql0, schemaPlus));
      System.out.println("DIAG q2 " + diag(sql1, schemaPlus));
    } catch (Throwable e) {
      System.out.println("DIAG schema_or_setup " + clip(e));
    }
    System.out.flush();

    final long t0 = System.currentTimeMillis();
    VerificationResult r;
    try {
      r = Verification.verify(Arrays.asList(sql0), Arrays.asList(sql1), schemaString).get(0);
    } catch (Throwable e) {
      System.out.println("EXCEPTION " + clip(e));
      System.out.flush();
      System.exit(3);
      return;
    }
    System.out.println("VERIFY_MS " + (System.currentTimeMillis() - t0));
    System.out.println("RESULT " + r);
    System.out.flush();
    System.exit(0);
  }
}
