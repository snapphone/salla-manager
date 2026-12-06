import {getRequestConfig} from "next-intl/server";
import {cookies} from "next/headers";

export default getRequestConfig(async () => {
  const cookieStore = await cookies();
  const requestedLocale = cookieStore.get("NEXT_LOCALE")?.value;
  const locale = requestedLocale === "ar" ? "ar" : "en";

  return {
    locale,
    messages: (await import(`../messages/${locale}.json`)).default
  };
});
