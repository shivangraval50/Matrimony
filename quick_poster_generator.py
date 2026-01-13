import streamlit as st
from diffusers import StableDiffusionPipeline
import torch
from PIL import Image
import io


@st.cache_resource
def load_model():
    # Use runwayml/stable-diffusion-v1-5 for better quality
    model_id = "runwayml/stable-diffusion-v1-5"
    pipe = StableDiffusionPipeline.from_pretrained(
        model_id,
        torch_dtype=torch.float32,
        safety_checker=None
    )
    # Enable memory efficient attention
    pipe.enable_attention_slicing()
    return pipe


def generate_travel_poster(location, visitors, purpose):
    pipe = load_model()

    # Enhanced prompt for better quality while maintaining speed
    prompt = (
        f"professional travel poster of {location}, featuring {visitors} {purpose}, "
        f"high quality vintage poster style, vibrant colors, clean design, "
        f"Indian cultural elements, detailed illustration, travel advertisement aesthetic"
    )

    # Negative prompt to improve quality
    negative_prompt = "blurry, low quality, distorted, deformed, ugly, bad anatomy"

    # Generate with optimized parameters
    image = pipe(
        prompt=prompt,
        negative_prompt=negative_prompt,
        num_inference_steps=30,  # Increased steps for better quality
        height=640,  # Larger size for better details
        width=512,
        guidance_scale=7.5  # Better quality guidance
    ).images[0]

    return image


# Streamlit UI
st.title("Indian Travel Poster Generator")

# Create form with curated options
with st.form("travel_info"):
    # Popular Indian destinations with descriptive text
    locations = [
        "Taj Mahal in Agra at sunset",
        "Pink palaces of Jaipur",
        "Bustling markets of Delhi",
        "Gateway of India in Mumbai",
        "Pristine beaches of Goa",
        "Serene backwaters of Kerala",
        "Golden Temple of Amritsar at night",
        "Sacred ghats of Varanasi",
        "Lake Palace of Udaipur",
        "Tea gardens of Darjeeling"
    ]
    location = st.selectbox(
        "Select destination:",
        locations,
        help="Choose your preferred Indian destination"
    )

    # Enhanced visitor options
    visitor_options = [
        "a solo traveler immersed in the scene",
        "a romantic couple enjoying the view",
        "a happy family experiencing",
        "friends exploring together"
    ]
    visitors = st.selectbox("Type of visitors:", visitor_options)

    # Detailed purpose options
    purpose_options = [
        "exploring historical architecture and monuments",
        "experiencing local culture and traditions",
        "enjoying scenic natural beauty",
        "participating in festivals and celebrations",
        "discovering local cuisine and markets"
    ]
    purpose = st.selectbox("Purpose of visit:", purpose_options)

    submit_button = st.form_submit_button("Generate Poster")

if submit_button:
    try:
        with st.spinner("Creating your poster (approximately 45 seconds)..."):
            poster = generate_travel_poster(location, visitors, purpose)

            # Display with fixed deprecation warning
            st.image(poster, caption=f"Travel Poster - {location}", use_container_width=True)

            # Add download button with higher quality image
            buf = io.BytesIO()
            poster.save(buf, format="PNG", quality=95)
            st.download_button(
                label="Download High-Quality Poster",
                data=buf.getvalue(),
                file_name=f"india_travel_{location.split()[0].lower()}.png",
                mime="image/png"
            )

    except Exception as e:
        st.error(f"An error occurred: {str(e)}")
        st.info("If you're having issues, try refreshing the page or clearing your browser cache.")

# Enhanced sidebar with useful information
st.sidebar.title("About")
st.sidebar.markdown("""
### Tips for Best Results
- The generation takes about 45 seconds for high-quality results
- Each destination has been carefully worded for optimal output
- Images can be downloaded in high resolution
""")

# Memory management
torch.cuda.empty_cache() if torch.cuda.is_available() else None