export const APP_NAME = 'Img Gen'
export const MAX_PROMPT = 500
export const ASPECTS = ['1:1', '3:2', '2:3', '16:9'] as const
export type Aspect = typeof ASPECTS[number]
