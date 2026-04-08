import dotenv from 'dotenv';
import dotenvExpand from 'dotenv-expand';

const envConfig = dotenv.config();
dotenvExpand.expand(envConfig);

function getEnvVar(name: string, required: boolean = true): string {
  const value = process.env[name];
  if (required && !value) {
    throw new Error(`Missing required environment variable: ${name}`);
  }
  return value || '';
}

export const config = {
  line: {
    channelAccessToken: getEnvVar('LINE_CHANNEL_ACCESS_TOKEN'),
    channelSecret: getEnvVar('LINE_CHANNEL_SECRET'),
  },
  database: {
    url: process.env.DATABASE_URL || `postgresql://${getEnvVar('POSTGRES_USER')}:${getEnvVar('POSTGRES_PASSWORD')}@${getEnvVar('POSTGRES_HOST')}:${getEnvVar('POSTGRES_PORT')}/${getEnvVar('POSTGRES_DB')}?schema=public`,
  },
  server: {
    port: parseInt(process.env.PORT || '3000', 10),
    nodeEnv: process.env.NODE_ENV || 'development',
  },
  gemini: {
    apiKey: getEnvVar('GEMINI_API_KEY', false),
    model: process.env.GEMINI_MODEL || 'gemini-2.0-flash',
  },
} as const;

export type Config = typeof config;
