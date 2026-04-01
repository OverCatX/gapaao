import dotenv from 'dotenv';

dotenv.config();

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
    url: getEnvVar('DATABASE_URL'),
  },
  server: {
    port: parseInt(process.env.PORT || '3000', 10),
    nodeEnv: process.env.NODE_ENV || 'development',
  },
} as const;

export type Config = typeof config;
