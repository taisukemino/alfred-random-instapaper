# Random Instapaper - Alfred Workflow

> 🤖 *This workflow was developed with [Claude Code](https://claude.ai/code)*

Randomly select and open articles from your Instapaper account.

## Installation

Click **[Random-Instapaper.alfredworkflow](Random-Instapaper.alfredworkflow)** → Click "View raw" to install.

## Setup

1. Get Instapaper API credentials:
   - Visit: https://www.instapaper.com/main/request_oauth_consumer_token
   - Request OAuth consumer credentials → Wait for approval email
2. Configure in Alfred: Right-click workflow → "Configure Workflow Environment Variables"
   - Add your consumer key, consumer secret, username, and password

## Usage

- `instapaper` - Random article from your unread list

## Notes

- Caches articles for 5 minutes
- Uses OAuth authentication with your credentials
- Check `~/.alfred_random_instapaper.log` for errors
