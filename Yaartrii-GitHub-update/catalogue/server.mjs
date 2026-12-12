import http from "node:http";
import catalogue from "./api.mjs";
const server = http.createServer(catalogue);
server.listen(Number(process.env.PORT || 8000), process.env.HOST || "127.0.0.1", () =>
  console.log("Yatrii API listening on port", server.address().port));
