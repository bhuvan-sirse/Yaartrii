export async function travellerApi<T>(path: string, method = "GET", body?: object): Promise<T> {
  let token = localStorage.getItem("yatrii_owner_token");
  if (!token) {
    token = crypto.randomUUID();
    localStorage.setItem("yatrii_owner_token", token);
  }
  const response = await fetch("/ai-api/" + path, {
    method, cache: "no-store",
    headers: {"X-Owner-Token": token, "Content-Type": "application/json"},
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    throw Error(typeof data.detail === "string" ? data.detail : "Request failed (" + response.status + ")");
  }
  return response.json();
}
export const money = (amount: number) => new Intl.NumberFormat("en-IN", {style:"currency", currency:"INR", maximumFractionDigits:0}).format(amount);
