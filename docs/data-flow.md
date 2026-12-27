# How data moves through ScamGuard

1. **Add a channel.** `user_channels` stores which account follows which channel. The channel and its posts are stored once, even if several accounts follow it.
2. **Collect.** `collector_service.py` downloads new posts from Telegram into `messages` and `message_texts`. Only public channels are accepted.
3. **Compare.** `analysis_service.py` starts by itself after new posts arrive, in the background. It compares posts of all channels of all accounts:

   | Match | Meaning |
   |---|---|
   | forwarded | Both posts are forwards of the same original |
   | exact | Same text after removing links, emoji and signatures |
   | near | Lightly edited copy, found by shared three-word sequences |
   | reworded | Same content in other words or another language, found by sentence embeddings |

   Pairs where one text negates the other are not matched. Results go to `post_groups` and `post_group_posts`.
4. **Label.** `narrative_model.py` runs the fine-tuned model on shared messages. The result is a *possible narrative*, not a verdict. Without a model nothing is labelled.
5. **Score.** `risk_score.py` gives each channel 0 to 100 points from the last 30 days, stored per day in `channel_risk`:

   | Part | Points |
   |---|---|
   | Shares possible narratives (how many, and what part of its shared messages) | 50 |
   | Shares messages with the same partner again and again | 20 |
   | Posts them within a short time of each other | 15 |
   | Part of its posts that is shared | 15 |

   70 and up is high, 40 and up is medium. A channel is not scored when the model has not checked its messages.
6. **Alert.** A possible narrative posted by several channels becomes an alert. Dismissing one is saved per account.

Embeddings and labels are saved (`text_embeddings`, `text_labels`), so only new texts are processed again. The first run on thousands of posts takes minutes.

The older engine (`backend/app/legacy/`) is kept only so the ML benchmark scripts still run. The app does not use it.
