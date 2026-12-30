# How data moves through ScamGuard

1. **Add a channel.** `user_channels` stores which account follows which channel. The channel and its posts are stored once, even if several accounts follow it.
2. **Collect.** `collector_service.py` downloads new posts from Telegram into `messages` and `message_texts`. Only public channels are accepted.
3. **Compare.** `analysis_service.py` starts by itself after new posts arrive, in the background. It compares posts of all channels of all accounts:

   | Match | Meaning |
   |---|---|
   | forwarded | Both posts are forwards of the same original |
   | exact | Same text after removing links, emoji and signatures |
   | near | Lightly edited copy, found by shared three-word sequences |
   | reworded | Same content in other words or another language, found by the sentence model `paraphrase-multilingual-mpnet-base-v2` |

   Pairs where one text negates the other are not matched.

   How the sentence model was chosen (December 2026): 270 pairs of real posts, picked by four models and judged without seeing the scores (by an AI assistant, not yet checked by a person). "Found" is the part of the same-story pairs found while 95% of the matches are correct, so it only counts pairs that at least one of the models ranked high.

   | Model | Found | Found, Romanian with Russian |
   |---|---|---|
   | **mpnet (used)** | **70%** | **68%** |
   | LaBSE | 52% | 37% |
   | multilingual-e5-base | 51% | 0% |
   | MiniLM (used before) | 47% | 11% |

   The app uses a stricter limit (0.83), where 98% of the checked matches were correct. BGE-M3 was too slow to run on a normal computer.

   Results go to `post_groups` and `post_group_posts`.
4. **Label.** `narrative_model.py` runs the fine-tuned model on every version of a shared message. The label of the message is their average. The result is *possible disinformation*, not a verdict. Without a model nothing is labelled.
   **Built-in channels.** `directory_service.py` also downloads the channels listed in `channel_directory.py` (first their last `SUGGESTED_CHANNELS_DAYS` days, 14 by default, later only new posts), one at a time, through your Telegram account. It runs at startup and after you add a channel or press "Get new posts". Their posts are compared with yours and take part in the risk score, but only messages that a followed channel also posted are kept, so they never cause notifications by themselves. A channel you don't follow is suggested when it posted at least two of the same messages as yours in the chosen period. Set `SUGGESTED_CHANNELS=false` to turn this off.
5. **Score.** `risk_score.py` gives each channel 0 to 100 points from the last 30 days, stored per day in `channel_risk`:

   | Part | Points |
   |---|---|
   | It posts possible disinformation (how many messages, and what part of those it has in common with other channels) | 50 |
   | It repeats that disinformation with the same channel (at least 2 messages, full at 5) | 20 |
   | It posts that disinformation at almost the same time as others (full within 5 minutes, none after 2 hours) | 15 |
   | Its posts also appear in other channels, ordinary news included (full at 30%) | 15 |

   Only a channel's own wording counts: a neutral report is not blamed for another channel's slanted version of the same story. 70 and up is high, 40 and up is medium. A channel is not scored when the model has not checked its messages.
6. **Alert.** Possible disinformation posted by several channels becomes a notification under the bell. Deleting one is saved per account.

Embeddings and labels are saved (`text_embeddings`, `text_labels`), so only new texts are processed again. The first run on thousands of posts takes minutes.

The older engine (`backend/app/legacy/`) is kept only so the ML benchmark scripts still run. The app does not use it.
