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
    url: process.env.DATABASE_URL || `postgresql://${getEnvVar('DB_USER')}:${getEnvVar('DB_PASSWORD')}@${getEnvVar('DB_HOST')}:${getEnvVar('DB_PORT')}/${getEnvVar('DB_NAME')}?schema=public`,
  },
  server: {
    port: parseInt(process.env.PORT || '3000', 10),
    nodeEnv: process.env.NODE_ENV || 'development',
  },
} as const;

export type Config = typeof config;
