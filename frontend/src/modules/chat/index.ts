// Public surface of the chat slice (Story 6.5): the coach chat on a finished result. Only the route
// layer (src/app) composes it into the thread; the result and upload slices never import it.
export { CoachChat } from "./CoachChat";
export { CHAT_COMPOSER_ID } from "./Composer";
export { CHAT_COPY } from "./copy";
export { useChatEnabled } from "./useChat";
